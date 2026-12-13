"""Compact contact graph dynamics training. Run Generate.cpp first."""
import argparse, copy, json, time, hashlib
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from Examm import Genome

torch.set_num_threads(1)
ROOT = Path(__file__).resolve().parent
N, D, ALPHA, FORCE = 80, 4, 1.04, 4.5e-5
IJ = torch.triu_indices(N,N,1)
POS = torch.tensor([.25,.008,.175])
GRAVITY = torch.tensor([0.,-9.80665,0.])
def cat(*x): return torch.cat(x,-1)

class Frame:
    """One disjoint union of graphs, with dictionaries sorted by canonical ID."""
    def __init__(self, state, prev=None):
        self.state=state
        b=len(state)
        p,v,r=state.reshape(-1,7).split([3,3,1],-1)
        self.node=cat(p/POS,v/.15,r/.0016,torch.zeros_like(r))
        self.mass=(1600*4*np.pi/3)*r.pow(3)
        with torch.no_grad():
            rows=IJ[:,None,:]+torch.arange(b)[None,:,None]*N
            i,j=rows.unbind(0)
            active=(p[j]-p[i]).square().sum(-1)<(ALPHA*(r[i,0]+r[j,0])).square()
            self.i,self.j=i[active],j[active]
            self.ids=self.i*(N*b)+self.j
            if prev is None or not prev.ids.numel():
                self.old=None
            else:
                self.old=torch.searchsorted(prev.ids,self.ids).clamp_max(len(prev.ids)-1)
                self.hit=(prev.ids[self.old]==self.ids)[:,None]
        i,j=self.i,self.j
        self.ends=torch.cat([i,j])
        self.peers=torch.cat([j,i])
        dp,dv=p[j]-p[i],v[j]-v[i]
        self.length=dp.norm(dim=-1,keepdim=True).clamp_min(1e-10)
        self.normal=-dp/self.length
        self.edge=cat(dp/.002,dv/.15,self.length/.002)
        self.raw=cat(p[i],v[i],r[i],dp,dv,self.length)

def trunk(width,latent=D,output=None):
    return nn.Sequential(nn.Linear(width,latent),nn.SiLU(),nn.LayerNorm(latent),
                         nn.Linear(latent,output or latent),nn.SiLU())

class Trace(nn.Module):
    def __init__(self,mode,latent=4,memory=4,rounds=2):
        super().__init__()
        if min(latent,memory,rounds)<1 or (mode=='EXAMM3' and (latent,memory)!=(4,4)):
            raise ValueError('Invalid network dimensions for '+mode)
        self.mode=mode
        self.latent=latent
        self.node=trunk(8,latent)
        self.edge=trunk(7,latent)
        self.init=trunk(7,latent,memory)
        self.key=nn.Linear(latent,latent,bias=False)
        self.query=nn.Parameter(torch.randn(latent))
        self.value=nn.Linear(latent,latent,bias=False)
        self.msg=nn.ModuleList([trunk(3*latent+memory,latent) for _ in range(rounds)])
        self.next=nn.ModuleList([trunk(2*latent,latent) for _ in range(rounds)])
        self.scale=nn.ParameterList([nn.Parameter(torch.ones(latent)) for _ in range(rounds)])
        self.external=nn.Sequential(nn.Linear(latent,latent),nn.SiLU(),nn.Linear(latent,3))
        self.force=trunk(latent+memory,latent)
        self.head=nn.Linear(latent,5) # normal, tangent xyz, coefficient
        with torch.no_grad():
            self.external[-1].bias.copy_(GRAVITY/10)
            self.external[-1].weight.mul_(.1)
            self.head.weight[1:4].mul_(.08)
            self.head.bias.copy_(torch.tensor([-1.,0,0,0,0]))
        self.cell=nn.GRUCell(2*latent,memory) if mode=='GRU' else Genome()

    def forward(self,f,memory=None,record=False,audit=False):
        h=self.node(f.node)
        e=self.edge(f.edge)
        birth=self.init(f.edge)
        old=birth if memory is None or f.old is None else torch.where(f.hit,memory[f.old],birth)
        q=(self.key(e)*self.query).sum(-1,keepdim=True)*(self.latent**-.5)
        val=self.value(e)
        # Softmax within each node's incident edges. Subtract its local maximum.
        score=q.repeat(2,1)
        M=score.new_full((len(h),1),-torch.inf)
        M.scatter_reduce_(0,f.ends[:,None],score.detach(),'amax',include_self=True)
        w=(score-M[f.ends]).exp()
        denom=w.new_zeros(len(h),1).index_add_(0,f.ends,w)
        w=w/denom[f.ends]
        pooled=h.new_zeros(h.shape).index_add_(0,f.ends,w*val.repeat(2,1))
        context=(pooled[f.i]+pooled[f.j])*.5
        m=self.cell(cat(e,context),old)
        if record:
            inputs=[f.raw,context,old]
            outputs=[h[f.i],e,birth,q,val,m]
        shared=cat(e,m).repeat(2,1)
        for k in range(len(self.msg)):
            message=self.msg[k](cat(shared,h[f.ends],h[f.peers]))
            agg=h.new_zeros(h.shape).index_add_(0,f.ends,message)
            if record: inputs.extend([h[f.i],h[f.j],agg[f.i]])
            y=self.next[k](cat(h,agg))
            h=h+self.scale[k]*y*torch.rsqrt(y.square().mean(-1,keepdim=True)+1e-5)
            if record: outputs.extend([message[:len(e)],h[f.i]])
        external=10*self.external(h)
        raw=self.head(self.force(cat(m,e)))
        fn=FORCE*F.softplus(raw[:,:1])
        ft=FORCE*raw[:,1:4]
        mu=.1+.9*torch.sigmoid(raw[:,4:])
        if record:
            inputs.append(h[f.i])
            outputs.extend([external[f.i],fn,ft,mu])
            return cat(*inputs,*outputs)
        tang=ft-(ft*f.normal).sum(-1,keepdim=True)*f.normal
        tang=tang*(mu*fn/(tang.norm(dim=-1,keepdim=True)+1e-12)).clamp_max(1.)
        force=f.normal*fn+tang
        total=external.new_zeros(external.shape).index_add_(0,f.ends,torch.cat([force,-force]))
        if audit:
            assert torch.isfinite(total).all() and torch.isfinite(external).all() and torch.isfinite(m).all()
            assert (fn>=0).all() and (mu>=.1).all() and (mu<=1).all()
            assert (tang.norm(dim=-1,keepdim=True)<=mu*fn+1e-10).all()
            assert ((tang*f.normal).sum(-1).abs()<1e-10).all()
            assert total.reshape(-1,N,3).sum(1).abs().max()<1e-8
        return external+total/f.mass,m

def dataset(path):
    raw=np.fromfile(path,dtype='<f8').reshape(24,33,N,7)
    assert np.isfinite(raw).all()
    return torch.tensor(raw,dtype=torch.float32)

def sequence(packs,ids):
    states=packs[ids]
    invdt=torch.tensor([960 if i%2 else 480 for i in ids])[:,None,None]
    frames=[]
    for t in range(32):
        f=Frame(states[:,t],frames[-1] if t else None)
        f.target=((states[:,t+1,:,3:6]-states[:,t,:,3:6])*invdt).reshape(-1,3)
        frames.append(f)
    return frames

def topology(frames):
    seen=set()
    edges=retained=returns=0
    for f in frames:
        curr=set(f.ids.tolist())
        edges+=len(curr)
        hits=int(f.hit.sum()) if f.old is not None else 0
        retained+=hits
        returns+=len(curr & seen)-hits
        seen.update(curr)
    return dict(edges=edges,retained=retained,recontacts=returns)

@torch.no_grad()
def measure(net,frames,reset=False):
    mem=None
    errors=[]
    for f in frames:
        acc,mem=net(f,None if reset else mem)
        errors.append(acc-f.target)
    e=torch.cat(errors)
    return dict(rmse=e.square().mean().sqrt().item(),mae=e.abs().mean().item())

def fit(mode,seqs,valid,scale,epochs,folder):
    torch.manual_seed(1719)
    net=Trace(mode)
    opt=torch.optim.AdamW(net.parameters(),lr=.006,weight_decay=1e-5)
    rng=np.random.default_rng(1917)
    best=float('inf')
    progress=[]
    start=time.perf_counter()
    for epoch in range(epochs):
        for param in opt.param_groups:
            param['lr']=.0005+.0055*(1+np.cos(np.pi*epoch/epochs))/2
        loss_sum=0
        for index in rng.permutation(len(seqs)):
            mem=None
            for t,f in enumerate(seqs[index]):
                if t%8==0:
                    if mem is not None: mem=mem.detach()
                    opt.zero_grad(set_to_none=True)
                    loss=0.
                pred,mem=net(f,mem)
                loss=loss+F.smooth_l1_loss(pred/scale,f.target/scale)/8
                if t%8==7:
                    loss.backward()
                    torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
                    opt.step()
                    loss_sum+=loss.item()
        val=measure(net,valid)['rmse']
        progress.append([epoch+1,loss_sum/(len(seqs)*4),val])
        if val<best:
            best=val
            best_epoch=epoch+1
            best_net=copy.deepcopy(net)
            torch.save(net.state_dict(),folder/(mode+'.pt'))
        if epoch%4==0 or epoch+1==epochs:
            print(mode,epoch+1,'valid',round(val,4),'best',round(best,4),'elapsed',round(time.perf_counter()-start,1),flush=True)
    return best_net,dict(epoch=best_epoch,valid_rmse=best,progress=progress)

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('data',type=Path)
    cli.add_argument('--epochs',type=int,default=24)
    cli.add_argument('--mode',choices=['GRU','EXAMM3','both'],default='both')
    args=cli.parse_args()
    packs=dataset(args.data/'packs.bin')
    train=[sequence(packs,list(range(start,start+4))) for start in range(0,16,4)]
    valid=sequence(packs,list(range(16,20)))
    test=sequence(packs,list(range(20,24)))
    scale=torch.cat([f.target for seq in train for f in seq]).std(0)
    target=torch.cat([f.target for f in test])
    print('scale',scale,'test',topology(test),'gravity rmse',float((target-GRAVITY).square().mean().sqrt()),flush=True)
    for mode in ['GRU','EXAMM3']:
        if args.mode not in ['both',mode]: continue
        net,log=fit(mode,train,valid,scale,args.epochs,args.data)
        log.update(parameters=sum(p.numel() for p in net.parameters()),test=measure(net,test),
                   reset=measure(net,test,True),test_graph=topology(test),train_scale=scale.tolist(),
                   gravity_rmse=(target-GRAVITY).square().mean().sqrt().item(),
                   data_sha256=hashlib.sha256((args.data/'packs.bin').read_bytes()).hexdigest())
        print(mode,log['test'],'reset',log['reset'],flush=True)
        (args.data/(mode+'.json')).write_text(json.dumps(log,indent=2)+'\n')

if __name__=='__main__': main()
