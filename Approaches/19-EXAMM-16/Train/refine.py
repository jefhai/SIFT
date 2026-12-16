"""Fit on matched trajectories, explicitly preserving weak responses."""
import json
from unittest.mock import patch
from fit import ROOT, Response, simulate, trajectory, torch, np, metrics, save, evaluate, rms
import contacts

# Each pair changes a single coefficient. In particular changes to the
# absolute static coefficient do not also change the sliding coefficient.
def profiles(train):
    bases=([(.56,.30,.68,.02),(.72,.36,1.,.055),(.40,.23,.35,0.),(.72,.34,1.35,.12)]
           if train else [(.64,.28,.83,.04),(.64,.31,1.18,.01)])
    rows=[]
    for s,k,f,r in bases:
        if train:
            axes=[(.40 if k>.25 else .25,.95 if k>=.34 else .72 if k>.26 else .56),
                  (.35*s,s),(.35,1.35),(0.,.12)]
        else:
            axes=[(.32,.76),(.47*s,.93*s),(.49,1.18),(.01,.09)]
        for i,values in enumerate(axes):
            for v in values:
                row=[s,k,f,r]
                row[i]=v
                assert row[0]*.35<=row[1]<=row[0], row
                rows.append(row)
    return np.array(rows)

def paired(training,out=None):
    with patch.object(contacts,'materials',return_value=profiles(training)):
        return torch.tensor(simulate('train' if training else 'valid',60 if training else 20,out=out))

def response_error(y,target):
    # Pairwise difference in the errors of absolute travel and surface slip.
    def paths(z):
        v,q=z.unbind(-1)
        return torch.stack([v.abs(),(v-q).abs()],-1)
    e=paths(y)-paths(target)
    return (e[:,1::2]-e[:,::2]).cumsum(0)

@torch.no_grad()
def validate(model,valid,matched):
    y=trajectory(model,valid)
    v=metrics(valid,y)
    err=response_error(trajectory(model,matched),matched[...,10:12])[-1].abs().mean().item()*2.5
    v['effect_mae_mm']=err
    v['score']=v['position_rmse_mm']+err+0.01*(v['speed_rmse_mm_s']+v['spin_surface_rmse_mm_s'])
    return v

def main():
    train=paired(True)
    matched=paired(False)
    regular=torch.tensor(simulate('train',60))
    valid=torch.tensor(simulate('valid',20))
    original=json.loads((ROOT/'Train/initial.json').read_text())
    net=Response(len(original['input.bias']))
    net.load_state_dict({k:torch.tensor(v) for k,v in original.items()})
    best=Response(len(original['input.bias']))
    best.load_state_dict(net.state_dict())
    rows=[dict(update=0,**validate(net,valid,matched))]
    score=rows[0]['score']
    rng=np.random.default_rng(16701)
    opt=torch.optim.AdamW(net.parameters(),lr=.002)
    for i in range(1800):
        if i==1200:opt.param_groups[0]['lr']=.0006
        ids=rng.integers(0,train.shape[1]//2,96)
        ids=(2*ids[:,None]+np.array([0,1])).reshape(-1)
        x=torch.cat([train[:,ids],regular[:,rng.integers(0,regular.shape[1],64)]],1)
        start=int(rng.integers(0,17)) if i%3 else 0
        x=x[start:start+32]
        y=trajectory(net,x)
        z=x[...,10:12]
        e=y-z
        d=response_error(y[:,:192],z[:,:192])
        loss=(e/(.012+z.abs().detach()*.3)).square().mean()+80*e.square().mean()
        loss=loss+2.5*e[...,0].cumsum(0).abs().mean()+5*d.abs().mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        opt.step()
        if (i+1)%50==0:
            rows.append(dict(update=i+1,**validate(net,valid,matched)))
            if rows[-1]['score']<score:
                score=rows[-1]['score']
                best.load_state_dict(net.state_dict())
            if (i+1)%300==0:print(rows[-1],flush=True)
    save(ROOT/'Results/refine.csv',rows)
    print('Best validation',min(rows,key=lambda r:r['score']))
    evaluate(best)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',help='Write paired fixtures and exit without training')
    args=parser.parse_args()
    if args.archive:
        paired(True,args.archive)
        paired(False,args.archive)
    else:
        main()
