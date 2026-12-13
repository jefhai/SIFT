"""Jointly tune evolved topology and motion head. Choose only on validation."""
import sys,csv,json
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from Model import Motion,check,source

torch.set_num_threads(4)
torch.manual_seed(781)
torch.use_deterministic_algorithms(True)
root=Path(sys.argv[1]).resolve()
recover='recover' in sys.argv
packed='packed' in sys.argv
contacts='constraints' in sys.argv or packed
dest=root/('Packed' if packed else 'Constraints' if contacts else 'Recover' if recover else 'Fit')
dest.mkdir(exist_ok=True)
def examples(split):
    files=sorted((root/'Samples').glob(f'*-{split}.npz'))
    groups=[]
    for f in files:
        sample=np.load(f)
        a=sample['rows']
        if split=='test':
            prior=np.concatenate([np.fromfile(p,np.uint32) for p in (root/'Teacher').glob('*-train/ids.bin')])
            ids=np.fromfile(root/'Teacher'/f.stem/'ids.bin',np.uint32)
            a=a[~np.isin(ids[sample['samples'][:,1]],prior)]
        groups.append(a)
    return torch.from_numpy(np.concatenate(groups))

def norm(x): return torch.linalg.vector_norm(x,dim=-1)
def loss(y,gate,target):
    activity=(norm(target)>.04).float()
    err=norm(y-target)
    # Motion, integrated short-time drift, motion energy proxy, rest classification.
    scale=norm(target)
    fit=(err+.35*err.square()/(1+scale)).mean()
    terminal=norm((y-target).sum(1)).mean()/8
    energy=((norm(y).square()-scale.square()).abs()/(1+scale)).mean()
    return fit+.28*terminal+.08*energy+.19*F.binary_cross_entropy_with_logits(gate,activity)

@torch.no_grad()
def metrics(rows,model,mode='normal'):
    if mode=='zero': y=torch.zeros_like(rows[:,:,-3:])
    elif mode=='persist': y=rows[:,:,20:23]
    else:
        chunks=[]
        for block in rows.split(2048):
            step,gate=model(block,reset=mode=='reset',ablate=mode=='no_core')
            chunks.append(step*(gate>0).unsqueeze(-1))
        y=torch.cat(chunks)
    truth=rows[:,:,-3:]
    e=norm(y-truth)
    moving=norm(truth)>.04
    actual=norm(y)>0
    return [len(rows),e.mean().item(),e.square().mean().sqrt().item(),norm((y-truth).sum(1)).mean().item(),
            e[moving].mean().item(),e[~moving].mean().item(),actual[moving].float().mean().item(),
            actual[~moving].float().mean().item(),e[norm(truth)>1].mean().item()]
fields=['windows','mean_mm','rms_mm','sum_error_8_mm','moving_mm','rest_mm','recall','false_active','fast_mm']
if __name__=='__main__':
    model=Motion()
    check(model)
    if len(sys.argv)>2 and sys.argv[2]=='test':
        model.load_state_dict(torch.load(dest/'best.pt',weights_only=True))
        data=examples('test')
        with (dest/'heldout.csv').open('w',newline='') as out:
            writer=csv.writer(out)
            writer.writerow(['method']+fields)
            for mode in ['zero','persist','normal','reset','no_core']:
                m=metrics(data,model,mode)
                writer.writerow([mode]+m)
                print(mode,m)
        sys.exit(0)
    data,valid=examples('train'),examples('valid')
    if recover:
        model.load_state_dict(torch.load(root/'Fit'/'best.pt',weights_only=True))
        noise=torch.from_numpy(np.concatenate([np.load(f)['rows'] for f in sorted((root/'Noise').glob('*-train.npz'))]))
        data=torch.cat([data,noise])
    if contacts:
        model.load_state_dict(torch.load(root/'Fit'/'best.pt',weights_only=True))
        future=torch.from_numpy(np.concatenate([np.load(f) for f in sorted((root/'Future').glob('*-train.npy'))]))
        noise=torch.from_numpy(np.concatenate([np.load(f)['rows'] for f in sorted((root/'Noise').glob('*-train.npz'))]))
        assert len(data)==len(future)==len(noise)
        if packed:
            extras=torch.from_numpy(np.concatenate([np.load(f)['rows'] for f in sorted((root/'Pressure'/'Samples').glob('*-train.npz'))]))
            assert extras.shape[1:]==(8,47)
            print('Packed windows',len(extras),flush=True)
            data=torch.cat([data,extras])
    epochs=18 if contacts else 20 if recover else 40
    optimizer=torch.optim.AdamW(model.parameters(),lr=.0025 if contacts else .003 if recover else .006,weight_decay=.0003)
    schedule=torch.optim.lr_scheduler.CosineAnnealingLR(optimizer,epochs,eta_min=.0005)
    best=float('inf')
    with (dest/'trace.csv').open('w',newline='') as handle:
        log=csv.writer(handle)
        log.writerow(['epoch','selection']+fields)
        for epoch in range(epochs):
            for indices in torch.randperm(len(data)).split(1024):
                rows=data[indices]
                if contacts:
                    ordinary=indices<len(future)
                    jitter=(torch.rand(len(rows))<.25) & ordinary
                    rows[jitter]=noise[indices[jitter]]
                y,logits=model(rows)
                total=loss(y,logits,rows[:,:,-3:])
                if contacts:
                    # Constraint supervision exists only on the train side.
                    # Penalize predicting more compression than in the reference.
                    d=future[indices[ordinary]]
                    error=y[ordinary]-rows[ordinary,:,-3:]
                    penetration=F.relu(d[:,:,:,3]-norm(d[:,:,:,:3]+error[:,:,None,:]))
                    wall=(rows[:,:,35:38]*y).sum(2)+rows[:,:,13]*2
                    total=total+2.0*penetration.square().sum(2).mean()+1.5*F.relu(-wall).square().mean()
                optimizer.zero_grad(set_to_none=True)
                total.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(),2)
                optimizer.step()
            schedule.step()
            m=metrics(valid,model)
            score=m[1]+.25*m[2]+.03*m[3]+.4*m[5]
            if score<best:
                best=score
                torch.save(model.state_dict(),dest/'best.pt')
                (dest/'motion.json').write_text(json.dumps(model.export(),indent=1)+'\n')
            print(epoch+1,round(score,6),*[round(x,4) for x in m],flush=True)
            log.writerow([epoch+1,score]+m)
            handle.flush()
