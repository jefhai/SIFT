"""Refine exchange weights on displaced DEM frames, over-weighting boundary failures."""
from Fit import *
from Graph import Exchange,separation
t.set_num_threads(2)
net=Exchange()
net.load_state_dict(t.load(root/'joint-edge.pt',weights_only=True))
patch=Patches()
opt=t.optim.Adam(net.parameters(),lr=.001)
with (source/'Results'/'contain.csv').open('w',newline='') as out:
    log=csv.writer(out)
    log.writerow(['update','deviation','clearance','overlap','calm','loss'])
    for k in range(280):
        idx,start=patch.choose(4)
        q,p,goal,r,geo=patch.get(idx,start)
        # Feed perturbed configurations through the same three tied layers.
        scale=t.rand(4,1,1)
        seed=goal+t.randn_like(goal)*(.38*scale**3)
        pred=net(seed,r,geo)
        err=norm(pred-goal).mean()
        sep=separation(pred,r,geo)
        # Treat uncertainty in irregular grains and flat walls separately.
        # Additional surface nodes with clearance samples from deep interpenetration to open air.
        x=t.linspace(-1.8,1.3,256)
        msg=net.messages(x,t.ones_like(x),1)
        intrusion=F.relu(1.004-x-msg)
        clearance=intrusion.amax()+intrusion.mean()+.01*msg.mean()
        # Penalize disturbance on stationary contacts.
        z=t.linspace(.997,1.06,72)
        calm=net.messages(z,t.ones_like(z),0).mean()
        loss=err+1.6*sep+4*clearance+180*calm
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        log.writerow([k+1,err.item(),clearance.item(),sep.item(),calm.item(),loss.item()])
save(net,'contain')
print(net.export())
