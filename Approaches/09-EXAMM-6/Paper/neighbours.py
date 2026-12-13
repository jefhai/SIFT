"""Undirected open-radius graph. One count per particle pair, no wall nodes."""
import numpy as np


def edges(x, cutoff=.025):
    c=np.floor(x.astype(np.float64)/cutoff).astype(np.int32)
    c-=c.min(0)
    base=int(c.max())+3
    code=c[:,0]+base*(c[:,1]+base*c[:,2])
    idx=code.argsort()
    pts=x[idx]
    codes,first,count=np.unique(code[idx],return_index=True,return_counts=True)
    slot=np.full(int(codes[-1])+base**2+base+2,-1,dtype=np.int32)
    slot[codes]=np.arange(len(codes))
    # Orient cell pairs by increasing padded Morton-free linear index.
    offsets=[k*base**2+j*base+i for k in range(2) for j in range(-1,2)
             for i in range(-1,2) if k*base**2+j*base+i>=0]
    cell1,off=np.nonzero(slot[codes[:,None]+offsets]>=0)
    cell2=slot[codes[cell1]+np.asarray(offsets)[off]]
    span=count[cell1]*count[cell2]
    pairs=np.repeat(np.arange(len(span)),span)
    rank=np.arange(len(pairs))-np.repeat(span.cumsum()-span,span)
    a=first[cell1[pairs]]+rank//count[cell2[pairs]]
    b=first[cell2[pairs]]+rank%count[cell2[pairs]]
    delta=pts[a]-pts[b]
    return int(np.count_nonzero((a<b)&((delta*delta).sum(1)<cutoff**2)))


if __name__=='__main__':
    rng=np.random.default_rng(54)
    for scale in (.01,.1,.6):
        x=rng.random((300,3),dtype=np.float32)*scale
        ref=np.triu(((x[:,None]-x[None,:])**2).sum(-1)<.025**2,k=1).sum()
        assert edges(x)==ref
    print('PASS exact pair counts against brute force')
