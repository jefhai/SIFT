"""Warm start on all 32-step windows and recorded high-speed panel data."""
from Patches import *
from Model import Motion,check
import csv,time
t.set_num_threads(5)
def corpus(split):
    data=np.memmap(root/'Evolution'/'Samples'/(split+'.bin'),dtype='<f4',mode='c').reshape(-1,32,47)
    return t.from_numpy(data)
def plates(split):
    return t.from_numpy(np.concatenate([np.load(f)['rows'] for f in sorted((root.parent/'Examm8'/'Samples').glob('*-'+split+'.npz'))]))
def cost(y,logits,target):
    scale=norm(target)
    active=(scale>.035).float()
    error=norm(y-target)
    # Distance, velocity error, integrated drift, energy change and classification.
    avg=(error+.40*error.square()/(1+scale)).mean()
    endpoint=norm((y-target).sum(1)).mean()/target.shape[1]
    energy=((norm(y).square()-scale.square()).abs()/(1+scale)).mean()
    return avg+.25*endpoint+.08*energy+.13*F.binary_cross_entropy_with_logits(logits,active)

@t.no_grad()
def score(model,data,reset=False):
    sums=[]
    for rows in data.split(768):
        y,logits,_=model(rows,reset=reset)
        y=y*vec(logits>0)
        err=norm(y-rows[:,:,-3:])
        sums.append([err.sum(),(err**2).sum(),norm((y-rows[:,:,-3:]).sum(1)).sum()])
    x=t.tensor(sums).sum(0)/(data.shape[0]*data.shape[1])
    return [x[0].item(),x[1].sqrt().item(),x[2].item()*data.shape[1]]
def save(model,name):
    t.save(model.state_dict(),root/(name+'.pt'))
    (root/(name+'.json')).write_text(json.dumps(model.export(),indent=1)+'\n')
if __name__=='__main__':
    start=time.perf_counter()
    model=Motion()
    check(model)
    data,valid=corpus('train'),corpus('valid')[::5]
    fast,fastval=plates('train'),plates('valid')[::4]
    epochs=14
    optimizer=t.optim.AdamW(model.parameters(),lr=.006,weight_decay=.0004)
    schedule=t.optim.lr_scheduler.CosineAnnealingLR(optimizer,epochs,eta_min=.0005)
    best=float('inf')
    with (source/'Results'/'regression.csv').open('w',newline='') as out:
        log=csv.writer(out)
        log.writerow(['epoch','score','demo_mean_mm','demo_rms_mm','demo_integrated_mm','panel_mean_mm','panel_rms_mm','panel_integrated_mm'])
        for epoch in range(epochs):
            model.train()
            ids=t.randperm(len(data)).split(1280)
            for k,indices in enumerate(ids):
                for rows in [data[indices],fast[t.randint(len(fast),(1536,))]]:
                    y,logit,_=model(rows)
                    loss=cost(y,logit,rows[:,:,-3:])
                    optimizer.zero_grad(set_to_none=True)
                    loss.backward()
                    t.nn.utils.clip_grad_norm_(model.parameters(),2.)
                    optimizer.step()
            schedule.step()
            model.eval()
            a,b=score(model,valid),score(model,fastval)
            val=a[0]+.18*a[1]+.035*a[2]+b[0]+.18*b[1]+.035*b[2]
            if val<best:
                best=val
                save(model,'warm')
            print(epoch+1,round(val,6),a,b,round(time.perf_counter()-start,1),flush=True)
            log.writerow([epoch+1,val]+a+b);out.flush()
