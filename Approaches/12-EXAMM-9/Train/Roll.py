"""Backpropagate through predicted positions, fresh adjacency and EXAMM memory."""
from Fit import *
from Graph import Exchange,separation

t.set_num_threads(2)
def step(model,edge,p,u,r,h,geo,rounds=3,reset=False):
    x=observations(p,r,u,geo)
    proposal,logit,h=model(x.reshape(-1,1,44),prev=h,reset=reset)
    prob=logit.sigmoid()
    gate=(logit>0).float()+(prob-prob.detach())
    q=p+(proposal[:,0]*gate).view_as(p)
    if edge:
        for _ in range(rounds):
            q=q+gate.view(len(q),-1,1)*(edge.layer(q,r,geo)-q)
    return q,h

def simulate(net,edge,patch,idx,start,horizon,training=False):
    p,old,_,r,_=patch.get(idx,start)
    u=p-old
    h=None
    part=0.
    sums=t.zeros(4)
    for k in range(horizon):
        true,_,goal,_,geo=patch.get(idx,start+k)
        pred,h=step(net,edge,p,u,r,h,geo)
        u=pred-p
        p=pred
        dist=norm(p-goal)
        dv=norm(u-(goal-true))
        kin=((norm(u).square()-norm(goal-true).square()).abs()/(1+norm(goal-true))).mean()
        sep=separation(p,r,geo)
        losses=t.stack([dist.mean(),dv.mean(),kin,sep])
        part=part+(losses*losses.new_tensor([1,.45,.08,4.])).sum()
        sums+=losses.detach()
        if training and ((k+1)%4==0 or k+1==horizon):
            (part/horizon).backward()
            part=0.
            h=h.detach();p=p.detach();u=u.detach()
    return sums/horizon

def learn():
    net=Motion()
    net.load_state_dict(t.load(root/'warm.pt',weights_only=True))
    edge=Exchange()
    edge.load_state_dict(t.load(root/'edge.pt',weights_only=True))
    data=Patches()
    valid=Patches('valid')
    fast=plates('train')
    seeds=t.arange(0,100,9)
    opt=t.optim.AdamW([dict(params=net.parameters(),lr=.00022),
                       dict(params=edge.parameters(),lr=.0007)],weight_decay=.0002)
    best=float('inf')
    start=time.perf_counter()
    with (source/'Results'/'roll.csv').open('w',newline='') as out:
        log=csv.writer(out)
        log.writerow(['updates','horizon','position_mm','step_mm','squared_motion_error_scaled','separation','score'])
        for i,horizon in enumerate([0]+[4]*32+[8]*24+[16]*16+[32]*8+[64]*8):
            if i:
                opt.zero_grad(set_to_none=True)
                simulate(net,edge,data,*data.choose(3,horizon),horizon,True)
                rows=fast[t.randint(len(fast),(512,))]
                y,logit,_=net(rows)
                anchor=cost(y,logit,rows[:,:,-3:])
                (.8*anchor).backward()
                nn.utils.clip_grad_norm_(net.parameters(),1.)
                nn.utils.clip_grad_norm_(edge.parameters(),.4)
                opt.step()
            if i%8==0:
                with t.no_grad():
                    a=simulate(net,edge,valid,seeds,1+seeds%33,32).tolist()
                    val=a[0]+.6*a[1]+.05*a[2]+6*a[3]
                    if val<best:
                        best=val
                        save(net,'joint');save(edge,'joint-edge')
                    log.writerow([i,horizon]+a+[val]);out.flush()
                    print(i,horizon,a,val,round(time.perf_counter()-start,1),flush=True)
if __name__=='__main__':learn()
