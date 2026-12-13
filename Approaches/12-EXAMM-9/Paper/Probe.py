"""Unhashed NumPy checks against the compiled frozen model on small 2D/3D scenes."""
import struct
import subprocess

import numpy as np

def norm(x):
    return np.linalg.norm(x,axis=-1)

def dot(a,b):
    return (a*b).sum(-1)

def nearest(p,side):
    axes=[1,0]+([2] if p.shape[1]==3 else [])
    dist=np.stack([gap for j in axes for gap in (p[:,j], side-p[:,j])],axis=1)
    which=dist.argmin(1)
    return dist.min(1),np.eye(3)[np.asarray(axes)[which//2]]*(1-2*(which%2))[:,None]

def pairs(p):
    diff=p[:,None,:]-p[None,:,:]
    length=norm(diff)
    valid=(length<2.52)&~np.eye(len(p),dtype=bool)
    return diff/np.maximum(1.e-6,length[:,:,None]),length,valid

def weighted(w,v):
    return (w[:,:,None]*v).sum(1)

def motion(g,x,b,prev):
    now=np.empty_like(prev)
    out=np.zeros((len(x),8))
    a=np.zeros_like(x)
    for i,n in enumerate(g['nodes']):
        raw=np.full(len(x),n['bias'])
        if n['input']>=0:raw+=x[:,n['input']]
        for e in g['edges']:
            if e['dst']==i:
                raw+=e['weight']*(prev if e['lag'] else now)[:,e['src']]
        now[:,i]=np.tanh(raw)
        if n['input']>=0:a[:,n['input']]=now[:,i]
        if n['output']>=0:out[:,n['output']]=now[:,i]
    z=np.concatenate((a,out),1)
    for i,row in enumerate(g['decoder']):
        z=z@np.array(row['w']).T+np.array(row['b'])
        if i<2:z=z/(1+np.exp(-z))
    d=(2*np.tanh(z[:,:8])[:,:,None]*b).sum(1)
    return 12*np.tanh(d/12)*(z[:,8:9]>0),now

def simulate(seed,graph,edge,gate,rounds,summed):
    dim=seed.shape[2]
    radius=.0036 if dim==2 else .0068
    side=(.8 if dim==2 else .6)/radius
    spatial=lambda x: np.pad(x,((0,0),(0,3-dim)))
    p=spatial(seed[1].astype(float)/radius)
    v=spatial((seed[1].astype(float)-seed[0])/radius)
    memory=np.zeros((len(p),len(graph['nodes'])))
    result=[]; dispatched=masked=0; max_change=0.
    def message(u,index):
        return (np.maximum(0,np.array(edge['centers'][index])-u[...,None])*
                np.array(edge['weights'][index])).sum(-1)
    for step in range(5):
        sd,n=nearest(p[:,:dim],side)
        gap=sd-1
        n[gap>=4]=0
        # Synthetic points stay far from hash wrap and cell aliasing.
        corners=np.floor(p/4)
        nearby=(np.abs(corners[:,None]-corners[None,:])<=1).all(-1)
        speed=norm(v)
        close=np.max(nearby*speed,axis=1)
        w=gate['weights']
        score=w[0]*speed/(speed+.04)+w[1]*close/(close+.04)+w[2]*close/(close+1)
        active=score>gate['cut']
        unit,length,mask=pairs(p)
        weight=np.clip((2.52-length)*1.5,0,1)*mask
        inner=np.clip(.25-4*(length-2),0,1)*mask
        movement=weight*np.minimum(1.,speed[None,:])
        vol=weight.sum(1)
        occupancy=inner.sum(1)
        activity=movement.sum(1)
        a=weighted(weight,unit)/np.maximum(1,vol[:,None])
        c=weighted(inner,unit)/np.maximum(1,occupancy[:,None])
        avg=(weight@v)/np.maximum(1,vol[:,None])
        m=weighted(movement,unit)/np.maximum(1,activity[:,None])
        zeros=np.zeros(len(p))
        x=np.stack([zeros,.15*vol,.4*occupancy,a[:,1],c[:,1],norm(c),.4*speed,.4*v[:,1],
                    .4*norm(avg),.4*avg[:,1],.4*norm(avg-v),.5*dot(v,a),activity/np.maximum(1,vol),
                    np.clip(.5*gap,-2,2),n[:,1],zeros,.5*dot(n,v),zeros,zeros,dot(a,n)],1)
        b=np.stack([v,avg,np.tile([0.,1.,0.],(len(p),1)),a,c,n,np.zeros_like(p),m],1)
        v,memory=motion(graph,x,b,memory)
        v[~active]=0;memory[~active]=0
        masked+=int(np.count_nonzero(active&np.all(v==0,axis=1)))
        active=active&np.any(v!=0,axis=1)
        dispatched+=int(active.sum())
        proposal=v.copy()
        for _ in range(rounds):
            q=p+v
            unit,length,mask=pairs(q)
            wt=message(length/2,0)*2*mask
            delta=weighted(wt,unit)/(1+edge['band']*wt.sum(1,keepdims=True))
            sample=(q+delta)[:,:dim]
            if summed:
                delta[:,:dim]+=message(sample,1)-message(side-sample,1)
            else:
                d,n=nearest(sample,side)
                delta+=message(d,1)[:,None]*n
            v[active]+=delta[active]
        max_change=max(max_change,float(np.max(np.abs(proposal-v))))
        p=p+v
        result.append(p[:,:dim])
    return np.array(result)*radius,dict(active_messages=dispatched,zeroed_by_classifier=masked,
                                       max_exchange_axis_mm=max_change)

def probe(folder,exe,graph,edge,rounds,gate,summed):
    checks=[]
    for dim in (2,3):
        radius=.0036 if dim==2 else .0068
        p=np.array([[.46,.87,1.18],[2.11,.91,.81],[3.60,1.00,1.15],[1.35,2.50,1.20],
                    [12.4,7.3,4.9],[13.9,7.1,6.0],[19.45,24.6,8.1],[35.4,32.4,32.8],
                    [37.1,32.4,32.8],[24.7,.91,7.3],[26.12,.91,7.2],
                    [26.14,2.95,7.5],[27.79,1.3,7.7]])[:,:dim]
        v=np.array([[-.13,-.12,.31],[.13,-.23,-.04],[.11,.04,-.10],[-.06,-.16,.04],
                    [.12,-.40,-.29],[-.10,.03,.11],[-.32,-.07,.25],[0,0,0],[0,0,0],
                    [.012,0,0],[0,0,0],[0,0,0],[0,0,0]])[:,:dim]
        seed=(np.stack([p-v,p])*radius).astype('<f4')
        src=folder/f'probe-{dim}.bin'
        dst=folder/f'probe-{dim}-pred.bin'
        with src.open('wb') as f:
            f.write(struct.pack('<II',len(p),dim))
            seed.tofile(f)
        subprocess.run([exe,src,dst,'5'],check=True)
        actual=np.fromfile(dst,dtype='<f4').reshape(6,len(p),dim)
        replay=folder/f'probe-{dim}-repeat.bin'
        subprocess.run([exe,src,replay,'5'],check=True)
        if dst.read_bytes()!=replay.read_bytes():
            raise RuntimeError('The same seeds did not replay deterministically')
        # The predictor must reject a stream carrying more than two frames.
        extra=folder/f'probe-{dim}-extra.bin'
        extra.write_bytes(src.read_bytes()+seed[1].tobytes())
        proc=subprocess.run([exe,extra,replay,'5'],capture_output=True)
        if proc.returncode==0 or b'Expected exactly two seed frames' not in proc.stderr:
            raise RuntimeError('Extra-frame rejection failed')
        if not np.array_equal(actual[0],seed[1]):
            raise RuntimeError('Seed output mismatch')
        expected,evidence=simulate(seed,graph,edge,gate,rounds,summed)
        deviation=float(np.abs(actual[1:]-expected).max()/radius)
        if not np.isfinite(deviation) or deviation>.002:
            raise RuntimeError(f'{dim}D five-step probe mismatch {deviation} mm')
        if not evidence['active_messages'] or (rounds and evidence['max_exchange_axis_mm']<=0):
            raise RuntimeError("Probe failed to exercise the motion and message paths")
        checks.append(dict(dim=dim,steps=5,points=len(p),max_axis_mm=deviation,
                           repeat_bit_exact=True,extra_frame_rejected=True,**evidence))
    print('Five-step CPU vs NumPy checks',checks,flush=True)
    return checks
