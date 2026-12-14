"""Analytic fixtures for the training objective only. No inference code is modified."""
import torch as t
from Core import gap, bed_head, width

def main():
    t.set_num_threads(1)
    t.set_default_dtype(t.float64)
    identity=t.eye(3)
    turn=t.tensor([[1.,0.,0.],[0.,0.,1.],[0.,-1.,0.]])
    box=[[0.,0.,0.,4.,.5,4.]]
    center=[0.,10.,0.]
    def expect(p,y,d,rotation=identity,boxes=box):
        v=t.tensor([[y]],requires_grad=True)
        geo=(t.tensor([[p]]),t.ones(1,1),t.tensor([[center]]),rotation[None,None],
             t.tensor([boxes]),t.tensor([[53.,64.]]))
        value=gap(v,geo).item()
        assert abs(value-d)<1e-10,(value,d)
        assert t.autograd.gradcheck(lambda v:gap(v,geo),(v,),eps=1e-6,atol=1e-5)
    # A sphere of radius 1 mm on a horizontal face moved up by .65 mm.
    expect([0.,10.85,0.],[0.,.65,0.],0.)
    expect([0.,10.85,0.],[0.,.45,0.],-.2)
    expect([0.,10.85,0.],[0.,.8,0.],.15)
    # Endpoint normal changes from vertical to lateral. Include a rotated face,
    # an exterior edge and the nearest member of a separate box pair.
    expect([3.95,11.5,0.],[.85,-1.5,0.],-.2)
    expect([0.,10.,.85],[0.,0.,.65],0.,turn)
    expect([3.8,11.5,0.],[.8,-.2,0.],0.)
    expect([4.1,11.5,0.],[1.9,-.1,0.],-.1,boxes=box+[[7.,0.,0.,2.,.5,4.]])
    expect([0.,1.1,0.],[0.,-.21,0.],-.11)
    expect([51.,3.,0.],[1.4,0.,0.],-.4)
    expect([0.,3.,-62.], [0.,0.,-1.3],-.3)
    y=t.tensor([[0.,.65,0.]])
    assert abs(bed_head(y,width)[0,1].item()-.439942)<1e-6
    assert t.equal(bed_head(y,None),y)
    print('10 geometry and gradient fixtures and two proposal-head checks passed.')
if __name__=='__main__': main()
