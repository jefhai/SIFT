"""Matched-budget motion fitting. Only the arm's own training and validation tensors may be opened."""
from pathlib import Path
import json,sys,time,csv
import numpy as np
import torch as t
from torch import nn
from torch.nn import functional as F
from Model import Motion,source,check

def norm(a):return t.linalg.vector_norm(a,dim=-1)
def corpus(root,arm,split):
    assert split in ('train','valid')
    folder=root/('MPM' if arm=='MPM' else 'Evolution/Samples')
    data=np.memmap(folder/(split+'.bin'),dtype='<f4',mode='c').reshape(-1,32,47)
    scales=np.fromfile(folder/(split+'.scale'),np.float32) if arm=='MPM' else np.ones(len(data),np.float32)
    assert len(scales)==len(data)
    return t.from_numpy(data),t.from_numpy(scales)

def draw(groups,n):
    parts=[]
    for x,s in groups:
        i=t.randint(len(x),(n//len(groups),))
        parts.append((x[i],s[i]))
    return tuple(t.cat(a) for a in zip(*parts))

def coherent_fit(batch):
    x,s=batch
    u=x[:,:,20:23]
    y=x[:,:,-3:]
    mask=(x[:,:,13]>1.8)&(norm(u)>.05)&((x[:,:,10]<.002)|(x[:,:,1]<.001))
    feat=t.stack((u[mask],(x[:,:,26:29]/s[:,None,None])[mask]),2).double().numpy()
    target=y[mask].double().numpy()
    # Robust two-feature regression. Both persistence and downward response are fitted.
    w=np.ones(len(target))
    for _ in range(16):
        a=(feat*w[:,None,None]).reshape(-1,2).T
        coefficients=np.linalg.solve(a@feat.reshape(-1,2),a@target.reshape(-1))
        residual=np.linalg.norm(feat@coefficients-target,axis=1)
        w=1/np.maximum(.00002,residual)
    return t.tensor(coefficients,dtype=t.float32),int(mask.sum())

def prefilter(batch):
    x,s=batch
    speed=norm(x[:,:,-3:])
    motion=t.stack((norm(x[:,:,20:23]),norm(x[:,:,23:26]),norm(x[:,:,38:41])),dim=2).amax(2)
    positive=(speed>.012)
    possible=motion[positive&(motion>0)]
    cut=t.quantile(possible,.005).item()
    return dict(cut=cut,examples=speed.numel(),positives=int(positive.sum()),no_signal=int((positive&(motion==0)).sum()),
                proxy_recall=float((motion[positive]>cut).float().mean()))

def objective(y,l,x,s):
    target=x[:,:,-3:]
    size=norm(target)
    error=norm(y-target)
    z=x[:,:,23:26]
    # Recipients that start slowly, have moving neighbours and then move with them.
    receive=(norm(x[:,:,20:23])<.025)&(norm(z)>.025)&((target*z).sum(-1)>0)&(size>.012)&(x[:,:,18]==0)
    weight=1.+3*receive.float()
    drift=norm((y-target).cumsum(1)).mean()/8
    energy=((norm(y).square()-size.square()).abs()/(size+.15)).mean()
    label=(size>.012).float()
    return ((error+.25*error.square()/(size+.1))*weight).mean()+.20*drift+.06*energy+.032*F.binary_cross_entropy_with_logits(l,label)

@t.no_grad()
def validate(net,batch):
    rows,scales=batch
    sums=[]
    for x,s in zip(rows.split(768),scales.split(768)):
        y,l,_=net(x,s)
        delta=y*(l>0).unsqueeze(2)-x[:,:,-3:]
        d=norm(delta)
        sums.append(t.stack([d.sum(),d.square().sum(),norm(delta.sum(1)).sum(),(l>0).float().sum()]))
    a,b,c,d=(t.stack(sums).sum(0)/rows.shape[0]/32).tolist()
    return a,b**.5,c*32,d

def fit(root,arm,epochs=14,batches=72):
    t.set_num_threads(3)
    t.set_num_interop_threads(1)
    t.manual_seed(10097)
    start=time.perf_counter()
    dest=source/'Train'/arm
    net=Motion(source/'Evolution'/arm/'winner.json')
    check(net)
    materials=['DEM','MPM'] if arm=='Hybrid' else [arm]
    groups=[corpus(root,m,'train') for m in materials]
    valid=[corpus(root,m,'valid') for m in materials]
    sample=draw(groups,8192)
    gate=prefilter(sample)
    drift,n=coherent_fit(sample)
    gate['regression_rows']=n
    (dest/'gate.json').write_text(json.dumps(gate,indent=2)+'\n')
    print(arm,'coherent fit',drift,gate,flush=True)
    with t.no_grad():
        net.drift.copy_(drift)
        net.head[-1].bias[9]=-2.5
    net.drift.requires_grad_(False)
    # Equal budget per model, including balanced half batches for Hybrid.
    validation=draw(valid,8192)
    best=float('inf')
    optimizer=t.optim.AdamW(net.parameters(),lr=.006,weight_decay=.00035)
    sched=t.optim.lr_scheduler.CosineAnnealingLR(optimizer,epochs,eta_min=.00045)
    with (source/'Results'/('fit-'+arm+'.csv')).open('w',newline='') as stream:
        log=csv.writer(stream)
        log.writerow(['epoch','valid_loss','mean','rms','integrated','active_fraction'])
        for epoch in range(epochs):
            net.train()
            for k in range(batches):
                x,s=draw(groups,1536)
                y,l,_=net(x,s)
                loss=objective(y,l,x,s)
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(),2.)
                optimizer.step()
            sched.step()
            net.eval()
            a,b,c,d=validate(net,validation)
            score=a+.16*b+.045*c
            if score<best:
                best=score
                g=net.export()
                g['selected_epoch']=epoch+1
                g['material']=arm
                (dest/'motion.json').write_text(json.dumps(g,indent=1)+'\n')
            log.writerow([epoch+1,score,a,b,c,d]);stream.flush()
            print(arm,epoch+1,round(score,6),round(a,6),round(c,6),round(time.perf_counter()-start,1),flush=True)
if __name__=='__main__':fit(Path(sys.argv[1]).resolve(),sys.argv[2])
