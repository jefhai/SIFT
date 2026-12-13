"""Fine-tunable sparse EXAMM core with a common vector-valued motion head."""
from pathlib import Path
import json
import torch
from torch import nn

source=Path(__file__).resolve().parents[1]
class Motion(nn.Module):
    def __init__(self,path):
        super().__init__()
        self.path=path
        self.graph=g=json.loads(path.read_text())
        self.n=n=len(g['nodes'])
        self.state=g['state']
        assert 1<=len(self.state)<=4
        self.inputs=sorted([i for i,a in enumerate(g['nodes']) if a['input']>=0],key=lambda i:g['nodes'][i]['input'])
        self.outputs=sorted([i for i,a in enumerate(g['nodes']) if a['output']>=0],key=lambda i:g['nodes'][i]['output'])
        self.bias=nn.Parameter(torch.tensor([a['bias'] for a in g['nodes']]))
        W=torch.zeros((n,2*n))
        M=torch.zeros_like(W)
        depth=[0]*n
        for e in g['edges']:
            i=e['dst']
            j=e['src']+n*e['lag']
            assert j<i or n<=j<2*n
            W[i,j]=e['weight']
            M[i,j]=1
        for i in range(n):
            depth[i]=max([0]+[1+depth[j] for j in range(i) if M[i,j]>0])
        self.layers=[[i for i,a in enumerate(depth) if a==d and i not in self.inputs] for d in range(max(depth)+1)]
        self.layers=[ids for ids in self.layers if ids]
        self.w=nn.Parameter(W)
        self.register_buffer('mask',M)
        self.head=nn.Sequential(nn.Linear(29,28),nn.SiLU(),nn.Linear(28,16),nn.SiLU(),nn.Linear(16,10))
        self.drift=nn.Parameter(torch.tensor(g.get('drift',[0.,0.])))
        if 'decoder' in g:
            with torch.no_grad():
                for layer,w in zip(self.head[::2],g['decoder']):
                    layer.weight.copy_(torch.tensor(w['w']))
                    layer.bias.copy_(torch.tensor(w['b']))

    def core(self,x,reset=False,active=None,prev=None):
        n=self.n
        b,t,_=x.shape
        weights=self.mask*self.w
        inputs=torch.tanh(x+self.bias[self.inputs])
        # Build dense operations per depth from only the enabled EXAMM edges.
        columns=self.inputs+[i+n for i in self.state]
        blocks=[]
        for ids in self.layers:
            blocks.append((weights[ids][:,columns],self.bias[ids]))
            columns=columns+ids
        emit=[columns.index(i) for i in self.outputs]
        keep=[columns.index(i) for i in self.state]
        if prev is None: prev=x.new_zeros(b,len(keep))
        values=[]
        for step in range(t):
            z=torch.cat((inputs[:,step],prev),1)
            for w,a in blocks:
                z=torch.cat((z,torch.tanh(nn.functional.linear(z,w,a))),1)
            if not reset:
                prev=z[:,keep]
                if active is not None: prev=prev*active[:,step,None]
            values.append(z[:,emit])
        return inputs,torch.stack(values,dim=1),prev

    def forward(self,rows,scale,reset=False,ablate=False,active=None,prev=None):
        a,b,h=self.core(rows[:,:,:20],reset,active,prev)
        if ablate: b=torch.zeros_like(b)
        # Scale is physical millimetres per encoded unit. It can differ from grain radius.
        inv=scale.reshape(-1,1,1).reciprocal().expand(*a.shape[:2],1)
        raw=self.head(torch.cat([a,b,inv],-1))
        basis=rows[:,:,20:44].reshape(*raw.shape[:2],8,3)
        # Two learned experts. The low-rank head is fitted on coherent motion.
        free=self.drift[0]*basis[:,:,0]+self.drift[1]*inv*basis[:,:,2]
        coeff=2*torch.tanh(raw[:,:,:8])
        contact=(coeff.unsqueeze(-1)*basis).sum(-2)
        mix=raw[:,:,9:10].sigmoid()
        y=free+(contact-free)*mix
        return y,raw[:,:,8],h

    def export(self):
        g=json.loads(json.dumps(self.graph))
        for i,a in enumerate(g['nodes']): a['bias']=self.bias[i].item()
        for e in g['edges']: e['weight']=self.w[e['dst'],e['src']+self.n*e['lag']].item()
        g['drift']=self.drift.tolist()
        g['decoder']=[dict(w=m.weight.tolist(),b=m.bias.tolist()) for m in self.head if isinstance(m,nn.Linear)]
        return g

def check(model):
    import numpy as np
    data=np.fromfile(model.path.parent/'parity.bin',np.float32).reshape(-1,model.graph.get("steps",8),28)
    with torch.no_grad():
        diff=(model.core(torch.tensor(data[:,:,:20]))[1]-torch.tensor(data[:,:,20:])).abs().max().item()
    print('EXACT maximum absolute difference',diff,flush=True)
    assert diff<2e-5
