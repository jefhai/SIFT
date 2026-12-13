"""Independent CPU checks and optional short position-based fine-tuning."""
import argparse, json, math
import numpy as np
import torch
from Train import ROOT, Trace, Frame, IJ, N, GRAVITY, dataset, sequence, topology, measure, cat

def wall_metadata(ids):
    """Recover each stationary box orientation. Same MT19937 draws as Generate.cpp."""
    values=[]
    for i in ids:
        rng=np.random.RandomState(88001+271*i+437)
        a,b,c=(rng.randint(0,2**32,3,dtype=np.uint32)>>8)/16777216.
        angle=a*2*math.pi
        values.append([math.sin(angle),math.cos(angle),.43*(b-.5),.28*(c-.5),1/(960 if i%2 else 480)])
    return torch.tensor(values,dtype=torch.float32)[:,None].split(1,-1)

def local(p,s,c):
    x,y,z=p.split(1,-1)
    return cat(c*x+s*z,y,c*z-s*x)

def drift(state,acc,wall):
    s,c,x,z,dt=wall
    p,v,r=state.split([3,3,1],-1)
    v=v+dt*acc.reshape_as(v)
    p=p+dt*v
    # Simultaneous symmetric half-overlap projection of the rebuilt pair set.
    i,j=IJ
    with torch.no_grad():
        b,e=torch.nonzero((p[:,i]-p[:,j]).square().sum(-1)<(r[:,i,0]+r[:,j,0]).square(),as_tuple=True)
    i,j=i[e],j[e]
    delta=p[b,i]-p[b,j]
    d=delta.norm(dim=-1,keepdim=True).clamp_min(1e-10)
    shift=.5*delta*((r[b,i]+r[b,j])/d-1)
    correction=torch.zeros_like(p).reshape(-1,3).index_add_(0,torch.cat([b*N+i,b*N+j]),torch.cat([shift,-shift]))
    p=p+correction.view_as(p)
    origin=cat(x,x*0,z)
    p,v=local(p-origin,s,c),local(v,s,c)
    lo=r+p.new_tensor([-.00410,0.,-.004275])
    hi=p.new_tensor([.00410,float('inf'),.004275])-r
    v=torch.where(((p<lo)&(v<0))|((p>hi)&(v>0)),0.,v)
    p=torch.maximum(lo,torch.minimum(hi,p))
    return cat(local(p,-s,c)+origin,local(v,-s,c),r)

def rollout(net,packs,ids,start=0,steps=32,audit=False):
    wall=wall_metadata(ids)
    state=packs[ids,start]
    prev=mem=None
    errors=[]
    for t in range(start,start+steps):
        f=Frame(state,prev)
        if net is not None:
            acc,mem=net(f,mem,audit=audit)
            prev=f
        else: acc=GRAVITY.expand(len(ids)*N,3)
        state=drift(state,acc,wall)
        # Squared vector distance in mm² for each grain, retaining trajectory IDs.
        errors.append(((state[:,:,:3]-packs[ids,t+1,:,:3])*1000).square().sum(-1).mean(-1))
    return torch.stack(errors)

@torch.no_grad()
def evaluate(net,packs):
    e=rollout(net,packs,[20,21,22,23],audit=True)
    assert torch.isfinite(e).all()
    return dict(all_steps_rmse_mm=float(e.mean().sqrt()),final_rmse_mm=float(e[-1].mean().sqrt()),
                final_by_seed_mm=e[-1].sqrt().tolist())

def fine_tune(net,packs,epochs,folder):
    # Kept separate from the shipped weights. Two drift steps and four scored steps.
    rng=np.random.default_rng(619)
    opt=torch.optim.AdamW(net.parameters(),lr=.00025,weight_decay=1e-5)
    best=float('inf')
    for epoch in range(epochs):
        for ids in rng.permutation(16).reshape(4,4):
            start=int(rng.integers(0,27))
            opt.zero_grad(set_to_none=True)
            loss=rollout(net,packs,ids.tolist(),start,6)[2:].mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            opt.step()
        with torch.no_grad():
            score=float(rollout(net,packs,[16,17,18,19]).mean().sqrt())
            if score<best:
                best=score
                torch.save(net.state_dict(),folder/(net.mode+'-rollout.pt'))
    net.load_state_dict(torch.load(folder/(net.mode+'-rollout.pt'),map_location='cpu',weights_only=True))
    return dict(valid_rmse_mm=best,test=evaluate(net,packs))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('data',type=type(ROOT))
    parser.add_argument('--latent',type=int,default=128)
    parser.add_argument('--memory',type=int,default=16)
    parser.add_argument('--rounds',type=int,default=8)
    parser.add_argument('--fine-tune',type=int,default=0,metavar='EPOCHS')
    cfg=parser.parse_args()
    packs=dataset(cfg.data/'packs.bin')
    torch.manual_seed(391)
    large=Trace('GRU',cfg.latent,cfg.memory,cfg.rounds)
    with torch.no_grad():
        frames=sequence(packs,[16])
        mem=None
        for f in frames:
            a,mem=large(f,mem,audit=True)
            assert a.shape==(N,3) and mem.shape==(len(f.i),cfg.memory)
        result={'untrained_GRU_forward':dict(latent=cfg.latent,memory=cfg.memory,rounds=cfg.rounds,
            frames=len(frames),parameters=sum(p.numel() for p in large.parameters()),**topology(frames))}
    weights=json.loads((ROOT/'weights.json').read_text())
    metrics=json.loads((ROOT/'metrics.json').read_text())
    test=sequence(packs,[20,21,22,23])
    result['gravity']=evaluate(None,packs)
    for mode in ['GRU','EXAMM3']:
        net=Trace(mode)
        net.load_state_dict({k:torch.tensor(v) for k,v in weights[mode].items()})
        measured=measure(net,test)
        assert abs(measured['rmse']-metrics[mode]['test']['rmse'])<1e-5
        result[mode]=evaluate(net,packs)
        if cfg.fine_tune:
            result[mode+'_optional']=fine_tune(net,packs,cfg.fine_tune,cfg.data)
    print(json.dumps(result,indent=2))
    out='optional.json' if cfg.fine_tune else 'rollout.json'
    (cfg.data/out).write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
