"""Small population of descendants of the EXAMM DEM winner. Fit through full 32-step histories."""
from pathlib import Path
import sys,json,csv,copy,time,hashlib
import torch as t
from torch.nn import functional as F
here=Path(__file__).resolve().parent
parent=here.parents[1]/'13-EXAMM-10'/'Train'
sys.path.insert(0,str(parent))
from Model import Motion
from Emit import emit
from Fit import corpus,norm
import numpy as np

def criterion(net,rows,train,reset=False):
    x=rows.clone()
    if train:
        # Random-walk velocity error shared across neighbouring frames.
        noise=t.randn_like(x[:,:,20:23]).cumsum(1)*.0012
        x[:,:,20:23]+=noise
        x[:,:,6]=norm(x[:,:,20:23])*.4
        x[:,:,7]=x[:,:,21]*.4
        x[:,:,10]=norm(x[:,:,20:23]-x[:,:,23:26])*.4
        x[:,:,11]=(x[:,:,20:23]*x[:,:,29:32]).sum(-1)*.5
        x[:,:,16]=(x[:,:,20:23]*x[:,:,35:38]).sum(-1)*.5
    y,l,_=net(x,x.new_ones(len(x)),reset=reset)
    target=rows[:,:,-3:]
    size=norm(target)
    near=rows[:,:,23:26]
    receive=(norm(rows[:,:,20:23])<.025)&(norm(near)>.012)&(rows[:,:,18]==0)&(size>.012)
    weight=1+2*receive.float()
    # Relax the activity decision during training. The exported decision is hard.
    p=(l*3).sigmoid() if train else (l>0).float()
    y=y*p.unsqueeze(-1)
    error=norm(y-target)
    trajectory=norm((y-target).cumsum(1)).mean()/8
    energy=(norm(y).square()-size.square()).abs()/(size+.15)
    quiet=(size<.002).float()
    # Cost of approaching the observed surface too closely under the proposed step.
    advance=((y-rows[:,:,38:41])*rows[:,:,35:38]).sum(-1)
    depth=F.relu(-2*rows[:,:,13]-advance)
    loss=((error+.23*error.square()/(size+.1))*weight+.085*energy+.3*quiet*norm(y)+.14*depth.square()).mean()
    loss=loss+.28*trajectory+.027*F.binary_cross_entropy_with_logits(l,(size>.012).float())
    return t.stack([loss,error.mean(),error.square().mean().sqrt(),trajectory*8,energy.mean(),depth.square().mean(),(quiet*norm(y)).mean(),(error*receive).sum()/receive.sum().clamp_min(1)])
@t.no_grad()
def assess(net,rows,reset=False):
    return t.stack([criterion(net,x,False,reset) for x in rows.split(512)]).mean(0).tolist()

def grow(g,seed):
    rng=np.random.default_rng(seed)
    g=copy.deepcopy(g)
    state=g['state']
    available=[i for i in range(20,len(g['nodes'])) if i not in state]
    if len(state)<4:state.append(int(rng.choice(available)))
    possible=[(i,j) for i in state for j in range(20,len(g['nodes'])) if not any(e['src']==i and e['dst']==j and e['lag']==1 for e in g['edges'])]
    # The extra memory channel must have an outgoing lagged edge.
    first=int(rng.choice([k for k,(i,j) in enumerate(possible) if i==state[-1]]))
    for k in [first,*rng.choice([k for k in range(len(possible)) if k!=first],3,replace=False)]:
        i,j=possible[k]
        g['edges'].append(dict(src=i,dst=j,lag=1,weight=float(rng.normal(0,.04))))
    g['parameters']=len(g['edges'])+len(g['nodes'])
    return g

def run(root,work):
    t.set_num_threads(3)
    t.set_num_interop_threads(1)
    t.manual_seed(1201)
    rows=corpus(root,'DEM','train')[0]
    valid=corpus(root,'DEM','valid')[0]
    valid=valid[t.randperm(len(valid))[:6144]]
    g=json.loads((parent/'DEM'/'motion.json').read_text())
    origin=copy.deepcopy(g)
    start=time.perf_counter()
    def save(g):
        (work/'trial.json').write_text(json.dumps(g))
        return Motion(work/'trial.json')
    def store(g):
        for key in ('valid_mse','reset_mse','selected_epoch','id'):
            g.pop(key,None)
        (here/'motion.json').write_text(json.dumps(g,indent=1)+'\n')
        (here/'Motion.hlsl').write_text(emit(g).replace('Train/Emit.py','Train/Core.py'))
    with (here/'core.csv').open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['generation','variant','epoch','states','edges','loss','mean_error_mm','batch_rms_mm','path_mm','energy','penetration_mm2','quiet_mm','receiver_mm'])
        def record(gen,var,epoch,net,reset=False):
            stats=assess(net,valid,reset)
            writer.writerow([gen,var,epoch,len(net.state),len(net.graph['edges']),*stats]);f.flush()
            print(gen,var,epoch,*[round(x,6) for x in stats],round(time.perf_counter()-start,1),flush=True)
            return stats[0]
        record(0,'original',0,save(g))
        champion=1e6
        for gen in range(1,3):
            base=copy.deepcopy(g)
            for var in range(3):
                net=save(base if var==0 else grow(base,gen*100+var))
                t.manual_seed(1200+gen)
                opt=t.optim.AdamW([dict(params=[net.bias,net.w],lr=.001),dict(params=net.head.parameters(),lr=.00048)],weight_decay=.0001)
                # Keep the previously regressed isolated-flight gain fixed in this motion branch.
                net.drift.requires_grad_(False)
                for epoch in range(1,5):
                    for _ in range(54):
                        x=rows[t.randint(len(rows),(1024,))]
                        loss=criterion(net,x,True)[0]
                        opt.zero_grad(set_to_none=True)
                        loss.backward()
                        t.nn.utils.clip_grad_norm_(net.parameters(),1.5)
                        opt.step()
                    fitness=record(gen,var,epoch,net)
                    if fitness<champion:
                        champion=fitness
                        g=net.export()
                        g['lineage']=base.get('lineage',[])+[dict(generation=gen,mutation=var,epoch=epoch)]
                        store(g)
        record(3,'selected',0,save(g))
        record(3,'reset',0,save(g),True)
        print('winner',g['lineage'],'updated recurrent edges',[(e['src'],e['dst'],e['weight']) for e in g['edges'] if e['lag']],flush=True)
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
