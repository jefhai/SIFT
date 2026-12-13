"""Training-only point clouds, pose samples and geometry, measured in mm."""
import torch as t
from torch import nn
import torch.nn.functional as F
import numpy as np
import json,sys
from pathlib import Path
source=Path(__file__).resolve().parents[1]
root=Path(sys.argv[1]).resolve()
t.manual_seed(9521)
t.set_num_threads(3)
t.set_num_interop_threads(1)
def norm(a):return t.linalg.vector_norm(a,dim=-1)
def dot(a,b):return (a*b).sum(-1)
def unit(a):return a/norm(a).clamp_min(1.e-6)[...,None]
def vec(x):return x[...,None]

class Patches:
    def __init__(self,split='train',count=800):
        stores=[]
        for path in sorted((root/'Data').glob('*-'+split))[:count]:
            cfg=json.loads((path/'input.json').read_text())
            p=np.fromfile(path/'particles.bin',np.float32).reshape(97,144,4)*1000
            pose=np.fromfile(path/'pose.bin',np.float32).reshape(97,5)
            c,s=np.cos(pose[:,4]),np.sin(pose[:,4])
            a,b=np.cos(pose[:,3]),np.sin(pose[:,3])
            axis=np.stack((c,a*0,-s,s*b,a,c*b,s*a,-b,c*a),1).reshape(97,3,3)
            boxes=np.zeros((9,6),np.float32)
            boxes[:,1]=-10000
            boxes[:len(cfg['boxes'])]=np.asarray(cfg['boxes'])*1000
            stores.append((p[:,:,:3],p[0,:,3],pose[:,:3]*1000,axis,boxes,
                           np.array([cfg['half_x'],cfg['half_z']],np.float32)*1000))
        assert len(stores)>0
        self.arrays=[t.from_numpy(np.stack(a)) for a in zip(*stores)]
        self.count=len(stores)
    def get(self,idx,start):
        p,r,c,R,box,ext=self.arrays
        return p[idx,start],p[idx,start-1],p[idx,start+1],r[idx],(
            c[idx,start,None],R[idx,start],c[idx,start+1,None],R[idx,start+1],box[idx],ext[idx])
    def choose(self,B,horizon=1):
        return t.randint(self.count,(B,)),t.randint(1,97-horizon,(B,))

def surface(p,data,all_edges=False):
    old,Ro,c,R,box,ext=data
    q=(p-c)@R.transpose(-2,-1)
    wall=p-(old+q@Ro)
    # Nearest point on the closest panel box, floor or tray side.
    with t.no_grad():
        a=q[:,:,None]-box[:,None,:,:3]
        g=a.abs()-box[:,None,:,3:]
        m=g.amax(-1)
        d=norm(F.relu(g))+m.clamp_max(0)
        i=d.argmin(-1)
        choose=(t.arange(len(p))[:,None],t.arange(p.shape[1]),i)
        e=g[choose];sign=t.where(a[choose]>=0,1.,-1.)
        n=t.where(vec(e.amax(-1)>0),unit(F.relu(e)),F.one_hot(e.argmax(-1),3).float())*sign
        n=n@R
        sx=ext[:,0,None]-p[:,:,0].abs()
        sz=ext[:,1,None]-p[:,:,2].abs()
        candidates=t.stack([d[choose],p[:,:,1],sx,sz],-1)
        if all_edges:
            axes=t.eye(3)[[1,0,2]].expand(*p.shape[:2],3,3)
            signs=t.stack((t.ones_like(sx),-p[:,:,0].sign(),-p[:,:,2].sign()),-1)
            directions=t.cat((n.unsqueeze(-2),axes*vec(signs)),2)
        dist,which=candidates.min(-1)
        empty=t.zeros_like(n)
        tray=t.stack([-(which==2).float()*p[:,:,0].sign(),(which==1).float(),-(which==3).float()*p[:,:,2].sign()],-1)
        n=t.where(vec(which==0),n,tray)
        wall=t.where(vec(which==0),wall,empty)
    if all_edges:
        return candidates+dot((p-p.detach()).unsqueeze(-2),directions),directions
    return dist+dot(p-p.detach(),n),n,wall

def neighbors(p,r,margin):
    # Discrete edge identities are recomputed on the predictions at each layer.
    with t.no_grad():
        d=t.cdist(p,p,compute_mode='donot_use_mm_for_euclid_dist')
        d.diagonal(dim1=1,dim2=2).fill_(10000.)
        b,i,j=t.where(d<r[:,:,None]+r[:,None,:]+margin)
    delta=p[b,i]-p[b,j]
    return b,i,j,norm(delta),unit(delta),r[b,i]+r[b,j]

def pool(value,b,i,p):
    return value.new_zeros(len(p)*p.shape[1],value.shape[-1]).index_add(
        0,b*p.shape[1]+i,value).view(len(p),p.shape[1],-1)

def observations(p,r,u,data):
    d,n,w=surface(p,data)
    b,i,j,length,dr,rr=neighbors(p,r,.52)
    gap=length-rr
    weight=((.52-gap)*1.5).clamp(0,1)
    inner=(.25-gap*4).clamp(0,1)
    vj=u[b,j]
    mot=norm(vj).clamp_max(1)*weight
    parts=pool(t.cat([vec(weight),vec(inner),vec(mot),dr*vec(weight),dr*vec(inner),vj*vec(weight),dr*vec(mot)],-1),b,i,p)
    vol,close,activity=parts[:,:,:3].unbind(-1)
    a,c,v,m=(parts[:,:,3:].view(*vol.shape,4,3)/t.stack([vol,close,vol,activity],2).clamp_min(1)[...,None]).unbind(2)
    gap=d-r
    n=n*vec(gap<4); w=w*vec(gap<4)
    orient=t.zeros_like(p);orient[:,:,1]=1
    basis=t.cat([u,v,orient,a,c,n,w,m],-1)
    features=t.stack([r-1,vol*.15,close*.4,a[:,:,1],c[:,:,1],norm(c),norm(u)*.4,u[:,:,1]*.4,
                  norm(v)*.4,v[:,:,1]*.4,norm(v-u)*.4,dot(u,a)*.5,activity/vol.clamp_min(1),
                  (gap*.5).clamp(-2,2),n[:,:,1],dot(n,w)*.5,dot(n,u)*.5,w[:,:,1]*.5,norm(w)*.5,dot(a,n)],-1)
    return t.cat([features,basis],-1)
