"""Fit two residual message passes under equal patch budgets. CPU only."""
import os
os.environ.update(CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import csv, hashlib
from Patches import *
sys.path.insert(0,str(source.parent/'09-EXAMM-6'/'Paper'))
from records import decode

t.set_num_threads(1)
out=source/'Results'
out.mkdir(exist_ok=True)
steps=320
batch=4

class Exchange(nn.Module):
    def __init__(self):
        super().__init__()
        self.centers=nn.Parameter(t.tensor([[.65,.90,1.06],[.38,.76,1.04]]))
        self.weights=nn.Parameter(t.tensor([[-1.9,-1.7,-1.9],[-1.4,-1.1,-1.4]]))
        self.band=nn.Parameter(t.tensor([-1.1]))

    def messages(self,d,r,kind):
        activation=F.relu(self.centers[kind]-vec(d/r))
        return (activation*F.softplus(self.weights[kind])).sum(-1)*r

    def layer(self,p,r,geo,mode):
        b,i,j,d,n,span=neighbors(p,r,.52)
        h=self.messages(d,span,0)
        agg=pool(t.cat([n*vec(h),vec(h)],1),b,i,p)
        q=p+agg[:,:,:3]/(1+F.softplus(self.band)*agg[:,:,3:])
        sd,sn=faces(q,geo,mode)
        return q+(vec(self.messages(sd,vec(r),1))*sn).sum(2)

    def forward(self,p,r,geo,mode):
        for _ in range(2):
            p=self.layer(p,r,geo,mode)
        return p

    def export(self):
        return dict(centers=self.centers.tolist(),weights=F.softplus(self.weights).tolist(),
                    band=F.softplus(self.band).item())

def faces(p,geo,mode):
    if mode=='DEM':
        return surface(p,geo,all_edges=True)
    width,dim=geo
    # Positions and bounds use the same dimensionless scales as MPM/Window.cpp.
    eye=t.eye(3)
    sd=t.cat((p,width[:,None,None]-p),-1)
    sd=t.where((dim==2)[:,None,None] & (t.arange(6)%3==2),10000.,sd)
    return sd,t.cat((eye,-eye),0)

class Sand:
    def __init__(self,split,windows):
        rng=np.random.default_rng(13031 if split=='train' else 20081)
        meta=list(csv.DictReader((source/'MPM'/'index.csv').open()))
        bank=[]
        for d in (2,3):
            records=[k for k in meta if k['split']==split and k['folder'].startswith(str(d))]
            n=windows//2
            for j,rec in enumerate(records):
                path=root/'MPM'/Path(rec['source'].replace('/','-'))
                with path.open('rb') as f:
                    f.seek(int(rec['offset']))
                    raw=f.read(int(rec['size']))
                assert hashlib.sha256(raw).hexdigest()==rec['sha256']
                a=decode(raw,d)
                scale=float(rec['length_mm'])/1000.
                width=(.8 if d==2 else .6)/scale
                for _ in range(n//len(records)+int(j<n%len(records))):
                    k=rng.integers(1,len(a)-1)
                    center=a[k,rng.integers(a.shape[1])]
                    ids=np.argsort(((a[k]-center)**2).sum(-1))[:96]
                    assert len(ids)==96
                    pad=np.zeros((3,96,3),'f')
                    pad[:,:len(ids),:d]=a[k-1:k+2,ids]/scale
                    bank.append((pad,width,d,len(ids)))
        self.bank=bank
        assert len(bank)==windows
        rng.shuffle(self.bank)

    def get(self,count,start):
        chunk=self.bank[start:start+count]
        p,width,d,n=zip(*chunk)
        pad=t.tensor(np.stack(p))
        axis=t.arange(3)[None,None,:]<t.tensor(d)[:,None,None]
        # Use only central particles in the loss to reduce crop-edge bias.
        mask=t.arange(96)[None,:]<t.minimum(t.tensor(n),t.tensor(72))[:,None]
        return pad[:,1],pad[:,0],pad[:,2],t.ones(count,96),(t.tensor(width,dtype=t.float32),t.tensor(d)),axis,mask

def examples(dem,mpm,k,kind,n):
    if kind=='MPM':return mpm.get(n,k*n)
    x,old,goal,r,geo=dem.get(*dem.choose(n))
    return x,old,goal,r,geo,1.,t.rand_like(r).argsort(dim=-1)<72

def loss(model,data,kind):
    x,old,goal,r,geo,axis,mask=data
    # Extrapolate the observed motion. Include unmodified and mildly perturbed
    # examples to learn response to drift without prescribing sphere separation.
    noise=t.randn_like(x)*t.rand(len(x),1,1)*.09*axis
    initial=x+(x-old)+noise
    estimate=model(initial,r,geo,kind)
    error=norm(estimate-goal)[mask]
    before=norm(initial-goal)[mask]
    # Compare local spacings to the clean reference, including its native overlap.
    b,i,j,d,_,rr=neighbors(estimate,r,.52)
    clean=norm(goal[b,i]-goal[b,j])
    select=mask[b,i]
    gap=(clean-d).clamp_min(0)[select]
    spacing=(gap.square()+2*gap.pow(4)).mean() if len(gap) else error.new_zeros(())
    cost=error.mean()+.4*error.square().mean()+.4*spacing
    return cost, before.mean().item(),error.mean().item()

def support(model):
    # Shared rigid support augmentation for the application boundary, using
    # known clean tangent placements and corrupted normal coordinates. This
    # affects training only and imposes no synthetic grain-pair targets.
    clean=1.005+t.rand(256,3).square()*1.5
    initial=clean-t.rand(256,3)*3.6
    unit=t.ones_like(clean)
    y=initial+model.messages(initial,unit,1)
    z=y+model.messages(y,unit,1)
    # Outward displacement beyond first clearance is also penalized.
    target=t.maximum(initial,clean.new_full((),1.005))
    return (y-target).abs().mean()+2*(z-target).abs().mean()+8*F.relu(1.-z).mean()

def fit(tag,dem,mpm,validation,log):
    t.manual_seed(198441)
    model=Exchange()
    opt=t.optim.Adam(model.parameters(),lr=.021)
    kinds=[tag] if tag!='Hybrid' else ['DEM','MPM']
    n=batch//len(kinds)
    for k in range(steps):
        opt.param_groups[0]['lr']=.021*(.03+.97*(1-k/steps)**1.3)
        stats=[loss(model,examples(dem,mpm,k,m,n),m) for m in kinds]
        cost=sum(e[0] for e in stats)/len(kinds)+support(model)
        opt.zero_grad(set_to_none=True)
        cost.backward()
        opt.step()
        log.writerow([tag,k+1,cost.item(),np.mean([e[1] for e in stats]),np.mean([e[2] for e in stats])])
    dest=out/'edge-shared.json' if tag=='Hybrid' else source/'Train'/tag/'edge.json'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(model.export(),indent=2)+'\n')
    print(tag,model.export(),flush=True)
    with t.no_grad():
        scores=[]
        for domain in ['DEM','MPM']:
            t.manual_seed(104443)
            before=[];after=[]
            for k in range(32):
                _,a,b=loss(model,examples(*validation,k,domain,batch),domain)
                before.append(a);after.append(b)
            scores.append([tag,domain,np.mean(before),np.mean(after)])
        x=t.linspace(-4,1,10001)
        for _ in range(2): x=x+model.messages(x,t.ones_like(x),1)
        print('Containment min max',float(x.min()),float(x.max()),flush=True)
        for row in scores:row.extend([float(x.min()),float(x.max())])
    return scores

def conditional(dem,mpm,validation):
    # One shared update schedule and patch budget. A known length unit selects
    # which 13-parameter scalar messages see each patch. No residual mixing.
    t.manual_seed(198441)
    experts=nn.ModuleDict({key:Exchange() for key in ('litter','sand')})
    opt=t.optim.Adam(experts.parameters(),lr=.021)
    route={'DEM':'litter','MPM':'sand'}
    with (out/'edge-conditioned-fit.csv').open('w',newline='') as f:
        log=csv.writer(f)
        log.writerow(['iteration','objective','DEM_before','DEM_after','MPM_before','MPM_after'])
        for k in range(steps):
            opt.param_groups[0]['lr']=.021*(.03+.97*(1-k/steps)**1.3)
            stats=[loss(experts[key],examples(dem,mpm,k,kind,batch//2),kind)
                   for kind,key in route.items()]
            # Reuse the same support augmentation samples for both experts.
            state=t.get_rng_state()
            lhs=support(experts['litter'])
            t.set_rng_state(state)
            rhs=support(experts['sand'])
            cost=(stats[0][0]+stats[1][0]+lhs+rhs)/2
            opt.zero_grad(set_to_none=True)
            cost.backward()
            opt.step()
            log.writerow([k+1,cost.item(),*stats[0][1:],*stats[1][1:]])
    summary={k:v.export() for k,v in experts.items()}
    scores=[]
    with t.no_grad():
        for kind,key in route.items():
            model=experts[key]
            t.manual_seed(104443)
            before=[];after=[]
            for k in range(32):
                _,a,b=loss(model,examples(*validation,k,kind,batch),kind)
                before.append(a);after.append(b)
            x=t.linspace(-4,1,10001)
            for _ in range(2):x=x+model.messages(x,t.ones_like(x),1)
            assert t.isfinite(x).all() and x.min()>=1.
            scores.append([key,kind,np.mean(before),np.mean(after),float(x.min()),float(x.max())])
    with (out/'edge-conditioned-validation.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['expert','domain','before_mm','after_mm','min_support_ratio','max_support_ratio'])
        w.writerows(scores)
    dest=source/'Train'/'Hybrid'/'edge.json'
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(summary,indent=2)+'\n')
    print('Conditional Hybrid',summary,scores,flush=True)

def check_exports():
    # Isolated support tests from the frozen positive coefficients. The same
    # distance-only response applies to each normal of a right-angle corner.
    read=lambda path: json.loads(path.read_text())
    frozen={tag:read(source/'Train'/tag/'edge.json') for tag in ('DEM','MPM')}
    frozen['Hybrid-shared']=read(out/'edge-shared.json')
    for key,cfg in read(source/'Train'/'Hybrid'/'edge.json').items():
        frozen['Hybrid-'+key]=cfg
    axis=t.linspace(-4.,1.,129)
    corner=t.cartesian_prod(axis,axis)
    rows=[]
    for name,cfg in frozen.items():
        centers=t.tensor(cfg['centers'])
        weights=t.tensor(cfg['weights'])
        assert weights.shape==centers.shape==(2,3)
        assert weights.min()>0 and cfg['band']>0 and np.isfinite(cfg['band'])
        floor=t.linspace(-4.,1.,10001)
        d=corner.clone()
        def response(x):
            return (F.relu(centers[1]-vec(x))*weights[1]).sum(-1)
        for _ in range(2):
            floor=floor+response(floor)
            d=d+response(d)
        assert floor.min()>=1 and d.min()>=1 and d.max()<1.02
        rows.append([name,float(centers[0].max()),len(floor),float(floor.min()),
                     len(d),float(d.min()),float(d.max()),int((d<1).any(1).sum())])
    with (out/'edge-support.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['model','pair_cutoff','floor_probes','floor_min','corners','corner_min','corner_max','corner_failures'])
        w.writerows(rows)

if __name__=='__main__':
    if '--verify-only' in sys.argv:
        check_exports()
        sys.exit(0)
    dem=Patches()
    mpm=Sand('train',steps*batch)
    validation=Patches('valid',100),Sand('valid',32*batch)
    if '--conditional-only' in sys.argv:
        conditional(dem,mpm,validation)
        check_exports()
        sys.exit(0)
    table=[]
    with (out/'edge-fit.csv').open('w',newline='') as f:
        log=csv.writer(f)
        log.writerow(['model','iteration','objective','before_mm','after_mm'])
        for tag in ('DEM','MPM','Hybrid'):
            table.extend(fit(tag,dem,mpm,validation,log))
    with (out/'edge-validation.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['model','domain','before_mm','after_mm','min_support_ratio','max_support_ratio'])
        w.writerows(table)
    conditional(dem,mpm,validation)
    check_exports()
