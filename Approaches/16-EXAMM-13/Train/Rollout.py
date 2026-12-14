"""Joint training on moving beds. Run with DATA_DIR INITIAL_MOTION_JSON OUTPUT_DIR [seed] [updates].
Only the DEM training and validation splits are opened. Units mm / 400 Hz step.
"""
from pathlib import Path
import json,sys,csv,time,math
here=Path(__file__).resolve().parent
v10=here.parents[1]/'13-EXAMM-10/Train'
v12=here.parents[1]/'15-EXAMM-12/Train'
sys.path.insert(0,str(v10))
from Patches import *
from Model import Motion
from Emit import emit
folder=Path(sys.argv[1])
start_graph=Path(sys.argv[2])
out=Path(sys.argv[3])
out.mkdir(exist_ok=True,parents=True)
seed=int(sys.argv[4]) if len(sys.argv)>4 else 13001
updates=int(sys.argv[5]) if len(sys.argv)>5 else 144
mode=sys.argv[6] if len(sys.argv)>6 else 'joint'
adaptive=mode in ('surface','shared','local','broad','pooled','middle')
assert adaptive or mode in ('joint','anchor','center','dense','blend','carry')
t.manual_seed(seed)
t.set_num_threads(2)
class Transport(Patches):
    def __init__(self,split,*,evaluate=False):
        assert split in ('train','valid') or (evaluate and split=='test')
        a=[]
        stops=[]
        for d in sorted(folder.glob('*-'+split)):
            meta=json.loads((d/'input.json').read_text())
            p=np.fromfile(d/'particles.bin','<f4').reshape(-1,144,4)*1000
            pose=np.fromfile(d/'pose.bin','<f4').reshape(-1,5)
            c,s=np.cos(pose[:,4]),np.sin(pose[:,4])
            q,b=np.cos(pose[:,3]),np.sin(pose[:,3])
            axis=np.stack([c,q*0,-s,s*b,q,c*b,s*q,-b,c*q],1).reshape(-1,3,3)
            boxes=np.zeros((9,6),np.float32);boxes[:,1]=-10000
            boxes[:len(meta['boxes'])]=np.array(meta['boxes'])*1000
            a.append((p[:,:,:3],p[0,:,3],pose[:,:3]*1000,axis,boxes,
                     np.array([meta['half_x'],meta['half_z']],np.float32)*1000))
            stops.append(meta['stop_frame'])
        self.count=len(a)
        assert len(a)==(256 if split=='train' else 64)
        self.arrays=[t.from_numpy(np.stack(z)) for z in zip(*a)]
        self.stops=t.tensor(stops)
    def choose(self,B,horizon):
        idx=t.randint(self.count,(B,))
        stop=self.stops[idx]
        # Start inside a stroke, across a brake, near engagement, or during relaxation.
        uniform=t.rand(B)
        x=t.stack([(16+uniform*(stop-16)).long(),stop-(uniform*horizon).long()-1,
                   12+(uniform*8).long(),stop+(uniform*60).long()])
        return idx,x[t.randint(4,(B,)),t.arange(B)].clamp(1,352-horizon)

class Trainable(nn.Module):
    def __init__(self):
        super().__init__()
        self.core=Motion(start_graph)
        self.core.drift.requires_grad_(False)
        a=json.loads((v10/'DEM/edge.json').read_text())
        b=json.loads((v12/'edge.json').read_text())
        self.pc=t.tensor(a['centers'][0]+b['centres'])
        self.wc=t.tensor(a['centers'][1])
        self.logp=nn.Parameter(t.tensor(a['weights'][0]+b['weights']).log())
        self.logw=nn.Parameter(t.tensor(a['weights'][1]).log())
        self.logband=nn.Parameter(t.tensor(b['band']).log())
        # The output activation is centered on a learned combination of shared motion.
        # It has the same three vector bases for every grain, with no tool-specific input.
        self.center=nn.Parameter(t.tensor([.47,.30,.17] if mode=='joint' else [.21,.14,.34]))
        self.logwidth=nn.Parameter(t.tensor(.49 if mode=='joint' else .4666268229).log())
    def basis(self):
        if adaptive:
            return F.softplus(self.center)*self.center.new_tensor(
                dict(surface=[0.,0.,1.],shared=[0.,.24,1.],local=[0.,.08,.32],broad=[0.,1.5,1.],pooled=[0.,1.2,.15],middle=[0.,.65,.65])[mode])
        if mode in ('blend','carry'):
            return t.softmax(t.cat([self.center,self.center.new_zeros(1)]),0)[:3]
        return self.center
    def edge(self,p,r,geo):
        b,i,j,d,n,rr=neighbors(p,r,.04)
        a=(F.relu(self.pc-vec(d/rr))*self.logp.exp()).sum(-1)*rr
        v=pool(t.cat((n*vec(a),vec(a)),1),b,i,p)
        q=p+v[:,:,:3]/(1+self.logband.exp()*v[:,:,3:])
        sd,sn=surface(q,geo,True)
        mag=(F.relu(self.wc-vec(sd/vec(r)))*self.logw.exp()).sum(-1)*vec(r)
        return q+(vec(mag)*sn).sum(2)
    def step(self,p,r,u,geo,h):
        x=observations(p,r,u,geo)
        B,N,_=x.shape
        raw,l,h=self.core(x.reshape(B*N,1,44),x.new_ones(B*N),prev=h)
        raw=raw.reshape(B,N,3)
        l=l.reshape(B,N)
        mean=x[:,:,23:26];wall=x[:,:,38:41]
        active=(norm(u)>.0247424338)|(norm(mean)>.04501089454)|(norm(wall)>.01107318886)
        hard=(l>0).float()
        # Straight-through activity gradient. Forward uses a hard decision.
        soft=t.sigmoid(3*l)
        gate=hard+(soft-soft.detach()) if self.training else hard
        a,b,c=self.basis()
        if adaptive:
            # A learned scalar activation. No velocity is added to the network's direction.
            context=b*dot(mean,mean)+c*dot(wall,wall)
            s2=(2*self.logwidth).exp()+context
            v=raw*vec((1+(dot(raw,raw)/s2).square()).pow(-.25))
        else:
            shift=a*u+b*mean+c*wall
            z=raw-shift
            v=shift+z*(1+((z*z).sum(-1,keepdim=True)*(-2*self.logwidth).exp()).square()).pow(-.25)
        y=p+vec(gate*active.float())*v
        h=h*active.reshape(-1,1)
        for _ in range(2):y=self.edge(y,r,geo)
        return y,h
    def save(self,epoch):
        m=self.core.export()
        e=dict(pair=self.logp.exp().tolist(),wall=self.logw.exp().tolist(),band=self.logband.exp().item(),
               center=self.basis().tolist(),width=self.logwidth.exp().item(),seed=seed,epoch=epoch,mode=mode)
        (out/'motion.json').write_text(json.dumps(m,indent=1)+'\n')
        (out/'transport.json').write_text(json.dumps(e,indent=1)+'\n')
        (out/'Motion.hlsl').write_text(emit(m).replace('Train/Emit.py','Train/Rollout.py'))
        def val(x):return '%.9ef'%x
        def V(v):return 'float3('+','.join(map(val,v))+')'
        edge='// Generated by Train/Rollout.py\nstatic const float attenuation='+val(e['band'])+';\n'
        for k,centres,weights in [('pair',self.pc.tolist(),e['pair']),('surface',self.wc.tolist(),e['wall'])]:
            terms=['dot(max(0.f,'+V(centres[i:i+3])+'-x),'+V(weights[i:i+3])+')' for i in range(0,len(weights),3)]
            edge+='float '+k+'Message(float x){return '+'+'.join(terms)+';}\n'
        (out/'Edge.hlsl').write_text(edge)
        a,b,c=map(val,e['center'])
        width=val(e['width'])
        s=(v10/'DEM/Bed.hlsl').read_text()
        s+='\n// Generated by Train/Rollout.py. Distinct activation for supported grains.\n'
        s+='float3 transportHead(float3 v,Features f){\n'
        if adaptive:
            s+=f'    float sq={width}*{width}+{b}*dot(f.b[1],f.b[1])+{c}*dot(f.b[6],f.b[6]);\n'
            s+='    float a=dot(v,v)/sq;\n    return v*rsqrt(sqrt(1.f+a*a));\n}\n'
        else:
            s+=f'    float3 shift={a}*f.b[0]+{b}*f.b[1]+{c}*f.b[6];\n'
            s+=f'    float3 z=v-shift;\n    float a=dot(z,z)/({width}*{width});\n'
            s+='    return any(v!=0.f)?shift+z*rsqrt(sqrt(1.f+a*a)):0.f;\n}\n'
        (out/'Bed.hlsl').write_text(s)

def rollout(net,bank,n,horizon):
    idx,start=bank.choose(n,horizon)
    p,old,_,r,geo=bank.get(idx,start)
    u=p-old
    if net.training and mode=='dense':
        p=p+(p.mean(1,keepdim=True)-p)*t.rand(n,1,1)*.09
    h=None
    mass=r.pow(3)
    mass=mass/mass.mean(1,keepdim=True)
    losses=[]
    for step in range(horizon):
        truth,_,target,_,geo=bank.get(idx,start+step)
        y,h=net.step(p,r,u,geo,h)
        v=y-p
        ref=target-truth
        err=norm(y-target)
        # Compare to the independent DEM's own contact depth at the endpoint.
        b,i,j,d,_,rr=neighbors(y,r,.01)
        gap=F.relu(t.minimum(norm(target[b,i]-target[b,j]),rr)-d)
        compression=(gap.square()*(1+3*gap/rr)).sum()/r.numel()
        def intrusion(z):
            d,_,_=surface(z,geo)
            return F.relu(r-d)
        wall=F.relu(intrusion(y)-intrusion(target)).square().mean()
        energy=(mass*((v*v).sum(-1)-(ref*ref).sum(-1))).mean(1).abs().mean()
        quiet=(norm(v)*(norm(ref)<.002)).mean()
        loss=t.stack([(mass*err).mean(),(mass*norm(v-ref)).mean(),compression,wall,energy,quiet])
        losses.append(loss)
        p,u=y,v
        if step%8==7:p,u,h=p.detach(),u.detach(),h.detach()
    return t.stack(losses).mean(0)
def main():
    train,valid=Transport('train'),Transport('valid')
    net=Trainable()
    opt=t.optim.AdamW([{'params':net.core.parameters(),'lr':dict(joint=.00012,anchor=.000018,center=0,dense=.000055,blend=.000018,carry=.000048).get(mode,.000012)},
       {'params':[net.logp,net.logw,net.logband],'lr':dict(joint=.009,dense=.003,carry=.0012).get(mode,0)},
       {'params':[net.logwidth],'lr':.009 if mode=='joint' else 0},
       {'params':[net.center],'lr':.020 if adaptive or mode in ('blend','carry') else .009}],weight_decay=.0001)
    weight=t.tensor([1.,.55,5.,3.,.36,.75])
    if mode=='dense':weight=t.tensor([1.,.55,45.,20.,.36,1.])
    best=float('inf')
    t0=time.monotonic()
    with (out/'fit.csv').open('w',newline='') as fp:
        w=csv.writer(fp)
        w.writerow(['update','validation','path_mm','step_mm','pair_mm2','surface_mm2','speed2_error','quiet_mm','width','elapsed_s'])
        for i in range(updates+1):
            if i%24==0 or i==updates:
                with t.no_grad(),t.random.fork_rng(devices=[]):
                    net.eval()
                    t.manual_seed(514)
                    score=t.stack([rollout(net,valid,4,12) for _ in range(4)]).mean(0)
                    val=weight@score
                    assert t.isfinite(val)
                    item=[i,val.item(),*score.tolist(),net.logwidth.exp().item(),time.monotonic()-t0]
                    print(*item,flush=True)
                    w.writerow(item);fp.flush()
                    if val<best:
                        net.save(i)
                        best=val.item()
                    net.train()
            if i==updates:break
            opt.zero_grad(set_to_none=True)
            # For the duration study keep the first 144 updates identical
            # even in a longer run. Default training retains its old schedule.
            short_phase=108 if '--extend-144' in sys.argv[7:] else updates*.75
            length=8 if i<short_phase else 32
            if mode!='joint' and (i+1)%48==0:length=128
            stats=rollout(net,train,3,length)
            loss=stats@weight
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(),.8,error_if_nonfinite=True)
            opt.step()
def evaluate(extension=None):
    """Frozen supported-route comparison. No optimizer, reference resets or model selection."""
    assert mode=='middle'
    split='test' if extension is None else 'valid'
    data=Transport(split,evaluate=split=='test')
    ids=sorted(p.name for p in folder.glob('*-'+split))
    models=[('EXAMM12',None),('EXAMM13',here)] if extension is None else [
        ('EXAMM13',here),('Extended',extension)]
    rows=[]
    with t.no_grad():
        for label,checkpoint in models:
            net=Trainable().eval()
            if checkpoint is not None:
                params=json.loads((checkpoint/'transport.json').read_text())
                assert params['mode']==mode
                net.core=Motion(checkpoint/'motion.json').eval()
                # Invert the positive parameterization to recover the saved activation.
                net.center[1:]=t.expm1(t.tensor(params['center'][1:])/.65).log()
                assert t.allclose(net.basis(),t.tensor(params['center']))
            else:
                net.center.fill_(-float('inf'))   # fixed EXAMM-12 output range
            for offset in range(0,data.count,8):
                idx=t.arange(offset,offset+8)
                start=data.stops[idx]-32
                assert start.min()>=1 and (start+64).max()<=352
                p,old,_,r,_=data.get(idx,start)
                u=p-old
                h=None
                errors=[]
                for k in range(64):
                    _,_,target,_,geo=data.get(idx,start+k)
                    y,h=net.step(p,r,u,geo,h)
                    u,p=y-p,y
                    errors.append(dot(p-target,p-target).mean(1))
                sq=t.stack(errors)
                assert t.isfinite(sq).all()
                for i,case in enumerate(idx):
                    rows.append(dict(folder=ids[case],model=label,
                        rmse_mm=sq[:,i].mean().sqrt().item(),
                        stop_rmse_mm=sq[31,i].sqrt().item(),
                        end_rmse_mm=sq[-1,i].sqrt().item()))
            print(label,'mean case RMSE (mm)',sum(a['rmse_mm'] for a in rows if a['model']==label)/data.count)
    name='HeldOut.csv' if extension is None else 'Validation.csv'
    with (out/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':
    if sys.argv[7:]==['--evaluate']:evaluate()
    elif len(sys.argv)==9 and sys.argv[7]=='--validate-extension':evaluate(Path(sys.argv[8]))
    else:main()
