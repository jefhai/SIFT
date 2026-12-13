"""Equivariant radial message layers. Rebuild edges on each latent geometry."""
from Patches import *
class Exchange(nn.Module):
    def __init__(self,all_faces=False):
        super().__init__()
        self.all_faces=all_faces
        # Three radial channels per edge kind. Thresholds, slopes, mixing and
        # density attenuation are trainable, shared across all message rounds.
        self.centers=nn.Parameter(t.tensor([[.65,.90,1.06],[.38,.76,1.04]]))
        self.weights=nn.Parameter(t.tensor([[-1.9,-1.7,-1.9],[-1.4,-1.1,-1.4]]))
        self.band=nn.Parameter(t.tensor([-1.1]))
    def gains(self):return F.softplus(self.weights)
    def messages(self,dist,scale,kind):
        x=dist[...,None]/scale[...,None]
        return (F.relu(self.centers[kind]-x)*self.gains()[kind]).sum(-1)*scale
    def layer(self,p,r,data):
        b,i,j,d,n,span=neighbors(p,r,.52)
        h=self.messages(d,span,0)
        ag=pool(t.cat([n*h[:,None],h[:,None]],1),b,i,p)
        total=ag[:,:,3]
        latent=p+ag[:,:,:3]/(1+F.softplus(self.band)*total[:,:,None])
        if not self.all_faces:
            sd,sn,_=surface(latent,data)
            return latent+vec(self.messages(sd,r,1))*sn
        sd,sn=surface(latent,data,all_edges=True)
        material=self.messages(sd,vec(r),1)
        return latent+(vec(material)*sn).sum(2)
    def forward(self,p,r,data,levels=3):
        for _ in range(levels):p=self.layer(p,r,data)
        return p
    def export(self):
        return dict(centers=self.centers.tolist(),weights=self.gains().tolist(),band=F.softplus(self.band).item())

def separation(p,r,data):
    b,i,j,d,n,rr=neighbors(p,r,0.)
    f=(rr-d)/rr
    sdf,_,_=surface(p,data)
    inside=F.relu((r-sdf)/r)
    # These penalties are only used to learn weights.
    return ((f**2+40*f**4).sum()+8*(inside**2).sum())/r.numel()

def pretrain():
    t.set_num_threads(2)
    data=Patches()
    exchange=Exchange()
    opt=t.optim.Adam(exchange.parameters(),lr=.01)
    trace=[]
    for i in range(440):
        idx,start=data.choose(5)
        x,_,goal,r,geo=data.get(idx,start)
        # Displaced and compacted observations. Learn joint latent coordinates
        # directly from the clean scene and spacing objectives.
        noise=t.randn_like(goal)*t.rand(len(x),1,1)*.47
        noise[:,:,1]-=goal[:,:,1]*(t.rand(len(x),1)**3)*.20
        seed=goal+noise
        guess=exchange(seed,r,geo)
        dist=norm(guess-goal).mean()
        cost=separation(guess,r,geo)
        # Also include quiet, nearly tangent pairs and single-surface impacts.
        z=t.linspace(.90,1.05,128)
        quiet=exchange.messages(z,t.ones_like(z),0)
        clean=(1-z).clamp_min(0)
        # Calibrate wall response on one-sided targets and clear air.
        a=t.linspace(-1.25,1.15,256)
        wall=exchange.messages(a,t.ones_like(a),1)
        loss=dist+1.6*cost+8*(quiet-.50*clean).abs().mean()+2*(wall-F.relu(1.001-a)).abs().mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        trace.append([i+1,dist.item(),cost.item(),loss.item()])
        if (i+1)%50==0:print(i+1,loss.item(),exchange.export(),flush=True)
    t.save(exchange.state_dict(),root/'edge.pt')
    np.savetxt(source/'Results'/'graph-pretrain.csv',trace,delimiter=',',header='iteration,distance_mm,separation,loss',comments='')
    (root/'edge.json').write_text(json.dumps(exchange.export(),indent=2))
if __name__=='__main__':pretrain()
