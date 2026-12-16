"""Evolve the width and recurrent wiring of a small contact cell. CPU PyTorch."""
from pathlib import Path
import argparse, json, csv, math, random
import numpy as np
import torch
from torch import nn
ROOT=Path(__file__).resolve().parents[1]
torch.set_num_threads(3)
DT=1/1200
SEED=170712

def fixtures(seed,n):
    """Randomized slip reversals, normal impacts, rolling and driven contacts.
    All profiles are held fixed for a window, with no material or scene labels."""
    rng=np.random.default_rng(seed)
    rand=lambda a,b:rng.uniform(a,b,(1,n))
    static=rand(.1,1.2)
    sliding=.05+(static-.05)*rand(0,1)
    wall=rand(0,1)<.55
    t=np.arange(16)[:,None]*DT
    kind=np.arange(n)%6
    approach=rand(-.6,3.4)*np.exp(-t*rand(40,520))
    slip=10**rand(-4,.3)*np.abs(np.cos(t*rand(0,760)))
    roll=10**rand(-5,-.15)*np.abs(np.sin(t*rand(0,820)))
    load=10**rand(-2.3,-.1)
    normal=load*(1+.4*np.sin(t*rand(1,820)))
    approach=np.where(kind<2,approach,rand(-.03,.03)*np.cos(550*t))
    normal=np.where(kind<2,np.maximum(approach,normal),normal)
    slip=np.where(kind==3,rand(0,.006)*(1+np.cos(800*t)),slip)
    slip=np.where(kind==4,rand(.05,.85)*np.abs(np.cos(t*rand(200,540))),slip)
    roll=np.where(kind==5,slip*.9,roll)
    return np.stack(np.broadcast_arrays(static,sliding,rand(0,.15),rand(0,1),rand(10,80),
                   rand(.8,1.6),np.where(wall,0,rand(.8,1.6)),rand(-.25,.03),approach,slip,roll,normal),axis=-1)

def describe_inputs():
    # Generation order is interleaved. The first two strata share a distribution.
    names=['Impact-A','Impact-B','Loaded-slip','Slow-stick','Sliding-reversal','Coupled-rolling']
    for i,name in enumerate(names):
        folder=ROOT/'Data'/'Synthetic'/f'{i+1:03d}-{name}'
        folder.mkdir(exist_ok=True,parents=True)
        spec=dict(generator='../../../Train/fit.py',function='fixtures',split='training',
                  seed=SEED,total_windows=9600,window_steps=16,sample_hz=1200,
                  index_start=i,index_stride=len(names),windows=1600)
        (folder/'fixture.json').write_text(json.dumps(spec,indent=2)+'\n')

def teacher(a):
    """Reduced-mass stick/slide return map. The two demand states carry shear
    and rolling history. Target normal recovery uses implicit compliance."""
    ms,mk,mr,e,k,r,b,gap,v,slip,roll,pressure=a.transpose(2,0,1)
    inv=(r**-3+np.where(b>0,1/np.maximum(.1,b)**3,0))/(4*np.pi/3*1600e-9)
    z=k*inv*DT**2
    z=z/(1+z)
    p=np.maximum(pressure,.00001)
    # The previous load rather than the unknown next impulse is available at inference.
    prev=np.vstack([np.zeros_like(pressure[0]),pressure[:-1]])
    u=lambda x,w:x/(np.abs(x)+w)
    x=np.stack([ms,mk,6*mr,e,z,u(v,.1),u(slip,.04),u(roll,.04),u(prev,.02),
                u(-gap,.03),(b==0).astype(float)],axis=2)
    shear=np.zeros_like(p[0]); spin=np.zeros_like(shear)
    labels=[]
    for i in range(len(x)):
        # Impulse divided by reduced mass, sphere I=2/5 mr^2.
        shear=.88*shear+slip[i]/3.5
        spin=.90*spin+roll[i]/2.5
        sliding=shear>ms[i]*p[i]
        rolling=spin>mr[i]*p[i]
        shear=np.where(sliding,mk[i]*p[i],shear)
        spin=np.minimum(spin,mr[i]*p[i])
        # Dissipative mobilization through the transition to full rolling.
        ratio=np.where(rolling,1.,.8+.2*spin/(mr[i]*p[i]+1.e-8))
        labels.append(np.stack([sliding.astype(float),ratio,e[i],.1+.8*z[i]],axis=-1))
    return torch.tensor(x,dtype=torch.float32),torch.tensor(np.stack(labels),dtype=torch.float32)

class Cell(nn.Module):
    def __init__(self,width,link):
        super().__init__()
        self.encode=nn.Linear(12,width)
        self.out=nn.Linear(width,4)
        self.link=link
    def forward(self,x):
        h=torch.zeros_like(x[0,:,:1])
        result=[]
        for u in x.unbind():
            state=torch.tanh(self.encode(torch.cat([u,h],1)))
            h=state[:,self.link:self.link+1]
            result.append(torch.sigmoid(self.out(state)))
        return torch.stack(result)
def train(genome,trainset,valid,updates,seed,parent=None):
    width,link=genome
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    net=Cell(width,link)
    if parent is not None:
        with torch.no_grad():
            for dst,src in zip(net.parameters(),parent.parameters()):
                s=tuple(slice(0,min(a,b)) for a,b in zip(dst.shape,src.shape))
                dst[s].copy_(src[s])
    opt=torch.optim.AdamW(net.parameters(),lr=.017,weight_decay=.0001)
    x,y=trainset
    weights=torch.tensor([1.,1.2,16.,6.])
    for i in range(updates):
        if i==int(.8*updates):opt.param_groups[0]['lr']=.004
        batch=rng.integers(0,x.shape[1],192)
        err=net(x[:,batch])-y[:,batch]
        loss=(err.square()*weights).mean()
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.)
        opt.step()
    with torch.no_grad():
        err=net(valid[0])-valid[1]
        rmse=err.square().mean((0,1)).sqrt()
        score=float((err.square()*weights).mean())+.00008*width
    return net,[width,link,updates,score,*map(float,rmse)]

def export(net,path):
    def f(x):return '%.9f'%float(x)
    def vec(row):return 'float4('+','.join(map(f,row))+')'
    def affine(b,w,inputs):
        return f(b)+''.join('+dot('+u+','+vec(w[4*i:4*i+4])+')' for i,u in enumerate(inputs))
    a,b,c,d=[p.detach().numpy() for p in net.parameters()]
    lines=['// Generated by 20-EXAMM-17/Train/fit.py','Response response17(float4 x,float4 y,float4 z){','    Response result;']
    for i,row in enumerate(a):lines.append(f'    float a{i}=tanh('+affine(b[i],row,['x','y','z'])+');')
    inputs=['float4('+','.join('a%d'%k for k in range(i,i+4))+')' for i in range(0,len(a),4)]
    for i in range(4):lines.append(f'    float l{i}='+affine(d[i],c[i],inputs)+';')
    lines.extend(['    result.law=float4(1.0,1.0,1.0,1.0)/(float4(1.0,1.0,1.0,1.0)+exp(-float4(l0,l1,l2,l3)));',
        '    result.h=a%d;'%net.link,'    return result;','}'])
    path.write_text('\n'.join(lines)+'\n')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--bulk',type=Path,required=True)
    parser.add_argument('--updates',type=int,default=650)
    args=parser.parse_args()
    describe_inputs()
    data=np.load(args.bulk)['contacts'].astype(float)
    assert data.shape[0]==16 and data.shape[2]==12 and np.isfinite(data).all()
    out=ROOT/'Results';out.mkdir(exist_ok=True)
    rng=np.random.default_rng(SEED)
    training=teacher(np.concatenate([fixtures(SEED,9600),data[:,rng.choice(data.shape[1],min(8000,data.shape[1]),replace=False)]],1))
    valid=teacher(fixtures(SEED+1,1600))
    log=[];pool=[]
    for index in range(6):
        parent=None
        if index<3:
            spec=[(8,0),(12,4),(16,7)][index]
        else:
            _,parent=sorted(pool,key=lambda x:x[0])[0]
            width=len(parent.encode.bias)
            if index==3:spec=width,(parent.link+3)%width
            elif index==4:spec=max(8,width-4),parent.link%max(8,width-4)
            else:spec=width,parent.link
        net,entry=train(spec,training,valid,args.updates,SEED+index,parent)
        pool.append((entry[3],net));log.append(entry)
        print(index,entry,flush=True)
    with (out/'selection.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['width','memory_index','updates','fitness','yield_rmse','rolling_fraction_rmse','restitution_rmse','recovery_rmse']);w.writerows(log)
    net=min(pool,key=lambda x:x[0])[1]
    (ROOT/'Train/weights.json').write_text(json.dumps(dict(link=net.link,params={k:v.tolist() for k,v in net.state_dict().items()}),indent=1)+'\n')
    export(net,ROOT/'Train/Cell.hlsl')
    with torch.no_grad():
        x,y=teacher(fixtures(SEED+2,2000));pred=net(x)
        vals=dict(windows=len(data[0]),audit_windows=x.size(1),width=len(net.encode.bias),state=net.link,rmse=(pred-y).square().mean((0,1)).sqrt().tolist())
        (out/'audit.json').write_text(json.dumps(vals,indent=2)+'\n')
        print(vals)
if __name__=='__main__':main()
