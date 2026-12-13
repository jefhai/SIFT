"""Adapt a graph embedding to Sift's frozen EXAMM genome 947."""
from pathlib import Path
import re
import torch
from torch import nn

# Read the exported constants directly to avoid duplicating the evolved weights.
source = (Path(__file__).resolve().parents[2] / '04-EXAMM-2' / 'Genome.hlsl').read_text()
bias = [float(v) for v in re.findall(r'tanh\(x\[\d+\]\+\(([^)]+)\)\)', source)]
nodes = []
for k in range(11, 17):
    block = source.split('float n%d;' % k, 1)[1].split('}', 1)[0]
    terms = re.findall(r'(?:\(frameNo\?n(\d+):0\)|n(\d+)|prev(\d+))\*\(([^)]+)\)', block)
    links = [(int(a or b or c), bool(c), float(w)) for a, b, c, w in terms]
    params = [float(x) for x in re.findall(r'const float w\d+=\(([^)]+)\)', block)]
    nodes.append((links, params))
assert len(bias) == 11 and [len(t) for t, _ in nodes] == [6, 9, 8, 7, 17, 17]

class Genome(nn.Module):
    """The five delayed input nodes are constants so that their delays remain exact."""
    def __init__(self, *args):
        super().__init__()
        self.adapter = nn.Linear(8, 6)
        self.register_buffer("bias", torch.tensor(bias))

    def forward(self, u, old):
        a,b,c,d,e,f = self.adapter(u).unbind(-1)
        ones = torch.ones_like(a)
        x = torch.stack([ones*.5, ones*.5, ones*.2, a,b,c, ones*(220/300),
                         ones*(121/300), d,e,f], -1)
        n = list(torch.tanh(x + self.bias).unbind(-1))
        past = {12: old[...,0], 13: old[...,1], 16: old[...,2]}
        for k,(links,w) in enumerate(nodes,11):
            v = sum((past[j] if delayed else n[j])*coef for j,delayed,coef in links)
            if k == 12:
                h = past[k]
                z = torch.sigmoid(v*w[3]+h*w[4]+w[5])
                y = z*h + (1-z)*torch.tanh(v*w[0]+h*w[1]+w[2])
            elif k == 13:
                h = past[k]
                z = torch.sigmoid(w[2]+h*w[1]+v*w[0])
                r = torch.sigmoid(w[5]+v*w[3]+h*w[4])
                y = h*z+(1-z)*torch.tanh(w[8]+v*w[6]+w[7]*r*h)
            else:
                y = torch.tanh(v+w[0])
            n.append(y)
        return torch.stack([n[12], n[13], n[16], n[15]], -1)

    def hlsl(self):
        def vec(a):
            return 'float4(' + ','.join('%.9e' % float(v) for v in a) + ')'
        lines = [source, 'float4 gUpdate(float4 emb,float4 ctx,float4 oldMem){',
                 'float x[11]={.5,.5,.2,0.,0.,0.,220./300.,121./300.,0.,0.,0.};']
        for j,w,b in zip([3,4,5,8,9,10],self.adapter.weight.detach(),self.adapter.bias.detach()):
            lines.append('x[%d]=dot(emb,%s)+dot(ctx,%s)+(%.9e);' % (j,vec(w[:4]),vec(w[4:]),float(b)))
        lines.extend(['float3 state=oldMem.xyz;', 'float2 heads=evaluate947(x,true,state);',
                      'return float4(state,heads.x);','}'])
        return '\n'.join(lines)+'\n'
