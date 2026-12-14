"""Paired refits of the existing two-state graph. Requires only the v10 training and validation corpus."""
from pathlib import Path
import csv, json, math, sys, time, argparse, re
import numpy as np
import torch as t
import torch.nn.functional as F
here=Path(__file__).resolve().parent
old=here.parents[1]/'13-EXAMM-10'/'Train'
v12=here.parents[1]/'15-EXAMM-12'/'Train'
sys.path.insert(0,str(old))
from Model import Motion
from Emit import emit
bed=(old/'DEM'/'Bed.hlsl').read_text()
width=float(re.search(r'const float width=([0-9.e+-]+)f;',bed)[1])
def norm(x):
    return t.linalg.vector_norm(x,dim=-1)

class Bank:
    """Reattach pose t+1 and the unshifted centre at t to each recorded window."""
    def __init__(self,root,split):
        assert split in ('train','valid')
        base=root/'Evolution'/'Samples'
        rows=np.memmap(base/(split+'.bin'),dtype='<f4',mode='c').reshape(-1,32,47)
        self.rows=t.from_numpy(rows)
        with (base/(split+'-cases.csv')).open() as file:
            cases=list(csv.DictReader(file))
        folders={r['folder']:i for i,r in enumerate(cases)}
        lookup=[]
        with (base/(split+'-windows.csv')).open() as file:
            for i,row in enumerate(csv.DictReader(file)):
                assert int(row['index'])==i
                lookup.append((folders[row['folder']],int(row['start']),int(row['grain'])))
        assert len(lookup)==len(rows)
        self.lookup=t.tensor(lookup)
        self.lift=t.tensor(['-Lift-' in row['folder'] for row in cases])
        records=[]
        for row in cases:
            folder=root/'Data'/row['folder']
            cfg=json.loads((folder/'input.json').read_text())
            assert cfg['split']==split
            pos=np.fromfile(folder/'particles.bin','<f4').reshape(97,144,4)*1000
            pose=np.fromfile(folder/'pose.bin','<f4').reshape(97,5)
            a,b=np.cos(pose[:,3]),np.sin(pose[:,3])
            c,s=np.cos(pose[:,4]),np.sin(pose[:,4])
            axes=np.stack([c,a*0,-s,s*b,a,c*b,s*a,-b,c*a],1).reshape(97,3,3)
            box=np.zeros((9,6),np.float32)
            box[:,1]=-10000
            box[:len(cfg['boxes'])]=np.array(cfg['boxes'])*1000
            ext=np.array([cfg['half_x'],cfg['half_z']],np.float32)*1000
            records.append((pos,pose[:,:3]*1000,axes,box,ext))
        self.pos,self.center,self.axes,self.box,self.ext=[t.from_numpy(np.stack(x)) for x in zip(*records)]
    def sample(self,index):
        i,start,grain=self.lookup[index].unbind(1)
        t0=start[:,None]+t.arange(32)
        t1=t0+1
        batch=i[:,None]
        point=self.pos[batch,t0,grain[:,None]]
        geo=(point[:,:,:3],point[:,:,3],self.center[batch,t1],self.axes[batch,t1],self.box[i],self.ext[i])
        return self.rows[index],geo,self.lift[i]

def gap(y,geo):
    p,r,c,axes,boxes,ext=geo
    q=p+y
    # Include all faces, not only the original nearest surface. All distances in mm.
    local=(axes@(q-c).unsqueeze(-1)).squeeze(-1)
    e=(local.unsqueeze(2)-boxes[:,None,:,:3]).abs()-boxes[:,None,:,3:]
    obb=(norm(F.relu(e))+e.amax(-1).clamp_max(0)).amin(-1)
    tray=t.minimum(q[:,:,1],(ext[:,None]-q[:,:,[0,2]].abs()).amin(-1))
    return t.minimum(obb,tray)-r

def bed_head(y,w):
    if w is None:return y
    a=y.square().sum(-1,keepdim=True)/w**2
    return y*t.rsqrt(t.sqrt(1+a*a))

def criterion(net,sample,train,endpoint,w,reset=False):
    rows,geo,lift=sample
    x=rows.clone()
    if train:
        x[:,:,20:23]+=t.randn_like(x[:,:,20:23]).cumsum(1)*.0012
        x[:,:,6]=norm(x[:,:,20:23])*.4
        x[:,:,7]=x[:,:,21]*.4
        x[:,:,10]=norm(x[:,:,20:23]-x[:,:,23:26])*.4
        x[:,:,11]=(x[:,:,20:23]*x[:,:,29:32]).sum(-1)*.5
        x[:,:,16]=(x[:,:,20:23]*x[:,:,35:38]).sum(-1)*.5
    y,l,_=net(x,x.new_ones(len(x)),reset=reset)
    target=rows[:,:,-3:]
    size=norm(target)
    receive=(norm(rows[:,:,20:23])<.025)&(norm(rows[:,:,23:26])>.012)&(rows[:,:,18]==0)&(size>.012)
    weight=1+2*receive.float()
    gate=(3*l).sigmoid() if train else (l>0).float()
    y=bed_head(y*gate.unsqueeze(-1),w)
    error=norm(y-target)
    trajectory=norm((y-target).cumsum(1)).mean()
    energy=(norm(y).square()-size.square()).abs()/(size+.15)
    quiet=(size<.002).float()
    if endpoint:
        depth=F.relu(-gap(y,geo))
    else:
        advance=((y-rows[:,:,38:41])*rows[:,:,35:38]).sum(-1)
        depth=F.relu(-2*rows[:,:,13]-advance)
    loss=((error+.23*error.square()/(size+.1))*weight+.085*energy+.3*quiet*norm(y)+.14*depth.square()).mean()
    loss=loss+.28*trajectory/8+.027*F.binary_cross_entropy_with_logits(l,(size>.012).float())
    if train:return loss
    rise=lift[:,None]&(rows[:,:,39]>.01)&(rows[:,:,36]>.9999)&(rows[:,:,13].abs()<.5)
    return t.stack([loss,error.mean(),error.square().mean(),trajectory,energy.mean(),depth.square().mean(),
                   (quiet*norm(y)).mean(),error[receive].sum(),receive.sum(),error[rise].sum(),rise.sum(),
                   (y-target)[:,:,1][rise].sum(),depth[rise].sum()])

@t.no_grad()
def score(net,valid,w,reset=False):
    z=t.stack([criterion(net,v,False,True,w,reset) for v in valid]).double()
    a=z.mean(0).tolist()
    a[2]=math.sqrt(a[2])
    agg=z.sum(0).tolist()
    assert agg[8]>0 and agg[10]>0
    return a[:7]+[agg[7]/agg[8],agg[9]/agg[10],agg[11]/agg[10],agg[12]/agg[10],int(agg[10])]

def emit_arm(out,net,arm,n,seed,w):
    out.mkdir(exist_ok=True)
    g=net.export()
    g['bed_width_mm']=w
    g['refit']=dict(arm=arm,steps=n,seed=seed,source='EXAMM-12')
    (out/'motion.json').write_text(json.dumps(g,indent=1)+'\n')
    (out/'Motion.hlsl').write_text(emit(g).replace('Train/Emit.py','Train/Core.py'))
    code=bed.split('float3 bedHead')[0]
    code+='// EXAMM-13 proposal head\nfloat3 bedHead(float3 v){\n'
    if w is not None:
        code+=f'    const float width={w:.9e}f;\n    float a=dot(v,v)/(width*width);\n    return v*rsqrt(sqrt(1.f+a*a));\n'
    else:code+='    return v;\n'
    (out/'Bed.hlsl').write_text(code+'}\n')

arms=['EndpointRaw','EndpointFixed','EndpointLearned','EndpointFree','OldRaw','OldFixed']
fields=['seed','arm','updates','width_mm','validation_score','mean_step_mm','rms_step_mm','cumulative_mm',
        'motion_energy_proxy','endpoint_depth_mm2','quiet_mm','receiver_mm','lift_step_mm','lift_bias_y_mm',
        'lift_depth_mm','lift_examples']

def run(args):
    t.set_num_threads(3)
    t.set_num_interop_threads(1)
    t.manual_seed(args.seed)
    args.out.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    train=Bank(args.data,'train')
    bank=Bank(args.data,'valid')
    ids=t.randperm(len(bank.rows),generator=t.Generator().manual_seed(1300))[:args.validation]
    assert len(ids)%256==0
    valid=[bank.sample(batch) for batch in ids.split(256)]
    with t.no_grad():
        mismatch=max((gap(t.zeros_like(x[:,:,44:47]),geo).clamp(-4,4)-2*x[:,:,13]).abs().max().item() for x,geo,_ in valid)
        print('Encoded clearance max discrepancy in mm',mismatch,flush=True)
        assert mismatch<.0001
        for x,geo,_ in valid:
            assert t.allclose(geo[1],x[:,:,0]+1,atol=.00001)
    with (args.out/'scores.csv').open('w',newline='') as file:
        log=csv.writer(file)
        log.writerow(fields)
        def report(arm,n,net,w):
            values=score(net,valid,w)
            log.writerow([args.seed,arm,n,w,*values]);file.flush()
            print(arm,n,w,*(round(z,6) for z in values),round(time.monotonic()-start,1),flush=True)
            return values[0]
        initial=v12/'motion.json'
        net=Motion(initial)
        report('Frozen12',0,net,width)
        for arm in args.arms:
            net=Motion(initial)
            t.manual_seed(args.seed)
            net.drift.requires_grad_(False)
            groups=[dict(params=[net.bias,net.w],lr=.001),dict(params=net.head.parameters(),lr=.00048)]
            if arm.endswith('Learned'):
                logwidth=t.nn.Parameter(t.tensor(math.log(width)))
                groups.append(dict(params=[logwidth],lr=.012))
            opt=t.optim.AdamW(groups,weight_decay=.0001)
            def head(training):
                if arm.endswith('Free') or (training and arm.endswith('Raw')):return None
                if arm.endswith('Learned'):return logwidth.exp() if training else logwidth.exp().item()
                return width
            best=math.inf
            for n in range(1,args.updates+1):
                sample=train.sample(t.randint(len(train.rows),(args.batch,)))
                loss=criterion(net,sample,True,arm.startswith('Endpoint'),head(True))
                opt.zero_grad(set_to_none=True)
                loss.backward()
                t.nn.utils.clip_grad_norm_(net.parameters(),1.5,error_if_nonfinite=True)
                opt.step()
                if n%args.period==0 or n==args.updates:
                    w=head(False)
                    metric=report(arm,n,net,w)
                    if metric<best:
                        best=metric
                        emit_arm(args.out/arm,net,arm,n,args.seed,w)
            reload=Motion(args.out/arm/'motion.json')
            assert abs(score(reload,valid,reload.graph['bed_width_mm'])[0]-best)<1e-6
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--seed',type=int,default=1301)
    p.add_argument('--batch',type=int,default=384)
    p.add_argument('--updates',type=int,default=144)
    p.add_argument('--period',type=int,default=48)
    p.add_argument('--validation',type=int,default=4096)
    p.add_argument('--arms',nargs='+',choices=arms,default=arms)
    run(p.parse_args())
