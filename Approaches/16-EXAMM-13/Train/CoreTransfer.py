"""Refit on mixed transport and original DEM windows. Replay held validation observations across the stop."""
from pathlib import Path
import csv, json, ctypes as ct, time, argparse, math
import numpy as np
import torch as t
import torch.nn.functional as F
from Core import Bank, Motion, v12, criterion, emit_arm, norm, gap, bed_head, width, arms

class Transport(Bank):
    def __init__(self,root,split,dll):
        assert split in ('train','valid')
        self.scenes=[]
        records=[]
        windows=[]
        observations=[]
        dll.extract.argtypes=[ct.c_float]*2+[ct.c_int]*4+[ct.c_void_p]*5
        dll.extract.restype=None
        for i,folder in enumerate(sorted(root.glob('*-'+split))):
            cfg=json.loads((folder/'input.json').read_text())
            assert cfg['split']==split and cfg['frames']==353 and cfg['grains']==144
            self.scenes.append(cfg)
            p=np.fromfile(folder/'particles.bin','<f4').reshape(353,144,4)
            poses=np.fromfile(folder/'pose.bin','<f4').reshape(353,5)
            boxes=np.asarray(cfg['boxes'],dtype=np.float32).reshape(-1,6)
            stop=cfg['stop_frame']
            # Validation uses all grains in the two windows flanking the stop.
            # Training also includes lift onset and a random time in the hold.
            if split=='train':
                rng=np.random.default_rng(130199+i)
                pairs=[(start,j) for start in (0,stop-32,stop,rng.integers(stop+32,321)) for j in rng.choice(144,48,replace=False)]
            else:
                pairs=[(start,j) for j in range(144) for start in (stop-32,stop)]
            sample=np.asarray(pairs,dtype=np.int32)
            windows.append(np.column_stack((np.full(len(sample),i,dtype=np.int32),sample)))
            rows=np.full((len(sample),32,47),np.nan,'<f4')
            dll.extract(cfg['half_x'],cfg['half_z'],353,144,len(boxes),len(sample),
                        *(v.ctypes.data for v in (p,poses,boxes,sample,rows)))
            assert np.isfinite(rows).all()
            starts=sample[:,0,None]+np.arange(32)
            ids=sample[:,1,None]
            assert np.array_equal(rows[:,:,44:],(p[starts+1,ids,:3]-p[starts,ids,:3])*1000)
            observations.append(rows)
            a,b=np.cos(poses[:,3]),np.sin(poses[:,3])
            c,s=np.cos(poses[:,4]),np.sin(poses[:,4])
            axes=np.stack([c,a*0,-s,s*b,a,c*b,s*a,-b,c*a],1).reshape(353,3,3)
            box=np.zeros((9,6),np.float32)
            box[:,1]=-10000
            box[:len(boxes)]=boxes*1000
            ext=np.array([cfg['half_x'],cfg['half_z']],np.float32)*1000
            records.append((p*1000,poses[:,:3]*1000,axes,box,ext))
        assert len(records)==(256 if split=='train' else 64)
        self.lift=t.ones(len(records),dtype=t.bool)
        self.lookup=t.from_numpy(np.concatenate(windows)).long()
        self.pos,self.center,self.axes,self.box,self.ext=[t.from_numpy(np.stack(x)) for x in zip(*records)]
        self.rows=t.from_numpy(np.concatenate(observations))
        for idx in t.arange(len(self.rows)).split(1024):
            rows,geo,_=self.sample(idx)
            assert (gap(t.zeros_like(rows[:,:,44:]),geo).clamp(-4,4)-2*rows[:,:,13]).abs().max()<.0001

def mixed(train,other,n):
    a,p,_=train.sample(t.randint(len(train.rows),(n,)))
    b,q,_=other.sample(t.randint(len(other.rows),(n,)))
    return t.cat([a,b]),tuple(t.cat([x,y]) for x,y in zip(p,q)),None

def fit(args,train):
    base=Bank(args.legacy,'train')
    model=Motion(args.out/'EndpointLearned/motion.json')
    t.manual_seed(args.seed)
    model.drift.requires_grad_(False)
    logwidth=t.nn.Parameter(t.tensor(math.log(model.graph['bed_width_mm'])))
    opt=t.optim.AdamW([dict(params=[model.bias,model.w],lr=.00045),dict(params=model.head.parameters(),lr=.00023),
                       dict(params=[logwidth],lr=.003)],weight_decay=.0001)
    for n in range(1,145):
        loss=criterion(model,mixed(train,base,192),True,True,logwidth.exp())
        opt.zero_grad(set_to_none=True)
        loss.backward()
        t.nn.utils.clip_grad_norm_(model.parameters(),1.5,error_if_nonfinite=True)
        opt.step()
        if n%48==0:print(n,loss.item(),logwidth.exp().item(),flush=True)
    model.graph['transfer_parent']=model.graph['refit']
    emit_arm(args.out/'EndpointTransport',model,'EndpointTransport',144,args.seed,logwidth.exp().item())
    path=args.out/'EndpointTransport/motion.json'
    g=json.loads(path.read_text())
    g['refit']['source']='EndpointLearned'
    path.write_text(json.dumps(g,indent=1)+'\n')

@t.no_grad()
def replay(name,model,w,valid,writer):
    total=[]
    for i,cfg in enumerate(valid.scenes):
        x,geo,_=valid.sample(t.arange(288*i,288*(i+1)))
        z=x.reshape(144,64,47)
        raw,g,_=model(z,t.ones(144))
        y=bed_head(raw*(g>0).float().unsqueeze(-1),w)
        d=y-z[:,:,-3:]
        depth=F.relu(-gap(y.reshape(288,32,3),geo)).reshape(144,64)
        nr=norm(d)
        row=[name,cfg['name'],cfg['group'],cfg['size_mix'],cfg['speed'],cfg['stop_frame']]
        for phase,part in [('approach',slice(0,32)),('after',slice(32,64))]:
            scored=d[:,part]
            err=nr[:,part]
            values=[err.mean().item(),err.square().mean().sqrt().item(),scored[:,:,1].mean().item(),
                    norm(scored.cumsum(1)).mean().item(),depth[:,part].mean().item()]
            writer.writerow(row+[phase,*values])
            total.append(values)
    print(name,np.mean(np.asarray(total).reshape(64,2,-1),0),flush=True)

def main(args):
    t.set_num_threads(3)
    t.set_num_interop_threads(1)
    dll=ct.CDLL(str((args.legacy/'Evolution/Window.dll').resolve()))
    if not args.replay:
        train=Transport(args.data,'train',dll)
        fit(args,train)
        del train
    valid=Transport(args.data,'valid',dll)
    with (args.out/'transfer.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['arm','scene','group','mix','speed','stop','phase','step_mm','rms_mm','bias_y_mm','cumulative_mm','endpoint_depth_mm'])
        net=Motion(v12/'motion.json')
        replay('Frozen12',net,width,valid,writer)
        for arm in arms+['EndpointTransport']:
            net=Motion(args.out/arm/'motion.json')
            replay(arm,net,net.graph['bed_width_mm'],valid,writer)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('legacy',type=Path)
    p.add_argument('data',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--seed',type=int,default=1311)
    p.add_argument('--replay',action='store_true')
    main(p.parse_args())
