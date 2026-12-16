"""Matched, load-controlled discrete-element contact histories. SI except for noted features."""
from pathlib import Path
import numpy as np
import json, csv

DT=1/400
# Static, sliding/static, surface multiplier, rolling. Hold out complete values.
def materials(split):
    if split=="train":
        rng=np.random.default_rng(16003)
        # A common base and one-factor sweeps, plus mixtures.
        axes=[[.25,.40,.56,.72,.95],[.35,.55,.8,1.],[.35,.68,1.,1.35],[0.,.02,.055,.12]]
        base=[.56,.8,.68,.02]
        rows=[base]+[base[:j]+[x]+base[j+1:] for j,axis in enumerate(axes) for x in axis if x!=base[j]]
        rows += [[float(rng.choice(a)) for a in axes] for _ in range(31)]
    elif split in ('valid','test','audit'):
        # Test uses no static, ratio, surface multiplier or rolling value seen by the fit.
        a,b,c,d=([.32,.64,.88],[.47,.7,.93],[.49,.83,1.18],[.01,.04,.09]) if split=="valid" else (
            [.29,.49,.83],[.43,.68,.88],[.43,.77,1.25],[.006,.032,.10])
        if split=='audit':
            a,b,c,d=[.34,.53,.87],[.41,.63,.91],[.52,.92,1.28],[.008,.037,.084]
        rows=[[a[i],b[j],c[(i+j)%3],d[(i+2*j)%3]] for i in range(3) for j in range(3)]
        rows += [[a[1],b[1],c[1],d[k]] for k in [0,2]]
    else:
        raise ValueError(split)
    return np.array([[s,round(s*t,6),f,r] for s,t,f,r in rows])

def fixture(seed,n,steps):
    rng=np.random.default_rng(seed)
    u=lambda a,b:rng.uniform(a,b,n)
    wall=(np.arange(n)//5)%2==0
    kind=np.arange(n)%5
    r=u(.55,1.53)
    other=u(.55,1.53)
    mass=4*np.pi/3*1600*1e-9/(1/r**3+np.where(wall,0.,1/other**3))
    speed=u(.04,.55)*rng.choice([-1,1],n)
    v=np.where(kind==0,speed,0.)
    q=np.where(kind==0,u(-.25,.25),0.)
    v[kind==1]=speed[kind==1]
    q[kind==1]=v[kind==1]
    t=np.arange(steps)[:,None]/(steps-1)
    drive=np.select([kind==2,kind==3,kind==4],
                    [14*t, np.sin(2*np.pi*t*1.5)*u(3,22), np.where(t<.4,9.,np.where(t<.6,-16.,0.))],default=0.)*DT
    # Controlled additional compression and normal impulses over a supported preload.
    extra=np.broadcast_to(u(0,48),(steps,n)).copy()
    extra[:,kind==2]=0.
    impact=np.where((kind==4)&(np.arange(steps)[:,None]%13==0),u(.01,.22),0.)
    return wall,kind,r,other,mass,v,q,drive,extra,impact

def simulate(split,groups,steps=48,sub=32,out=None):
    """One-dimensional shear in a tangent plane. The pair mode evolves relative translation
    and the sum of rolling surface speeds. Equal and opposite impulses use reduced mass."""
    seed={'train':16021,'valid':16031,'test':16033,'audit':16057}[split]
    values=materials(split)
    n=len(values)
    data=fixture(seed,groups,steps)
    wall,kind,r,other,mass,v,q,drive,extra,impact=[np.repeat(a,n,axis=-1) for a in data]
    mat=np.tile(values,(groups,1))
    static,kinetic,ratio,roll=mat.T
    static=static*np.where(wall,ratio,1.)
    kinetic=kinetic*np.where(wall,ratio,1.)
    h=DT/sub
    # Normal preload, history spring, dry sliding and rolling torque at the teacher only.
    kt=.45*36
    gamma=.14*np.sqrt(36*mass)
    spring=np.zeros_like(v)
    states=np.empty((steps,len(mass),12),dtype=np.float32)
    for k in range(steps):
        v=v+drive[k]
        before=v.copy()
        original=q.copy()
        normal=mass*(9.81+extra[k]+impact[k]/DT)
        for _ in range(sub):
            slip=v-q
            spring+=slip*h
            trial=kt*spring+gamma*slip
            force=np.where(abs(trial)>static*normal, np.sign(trial)*kinetic*normal,trial)
            spring=(force-gamma*slip)/kt
            dv=force*(h/mass)
            v-=dv
            q+=2.5*dv
            q-=np.sign(q)*np.minimum(abs(q),2.5*roll*normal*(h/mass))
        # Dimensionless contact observations. Compression is gap (mm) / reduced radius^3 (mm^3).
        depth=extra[k]*mass/36*1000
        pressure=depth*(1/r**3+np.where(wall,0.,1/other**3))
        states[k]=np.column_stack([mat,wall,pressure,impact[k],drive[k],before,original,v,q])
    if out is not None:
        root=Path(out)/split
        root.mkdir(exist_ok=True,parents=True)
        with (root/'manifest.csv').open('w',newline='') as f:
            w=csv.writer(f);w.writerow(['folder','group','mu_static','mu_sliding','surface_ratio','rolling'])
            for i in range(len(mass)):
                label=['Slide','Roll','Ramp','Cycle','Pulse'][kind[i]]+('-Wall' if wall[i] else '-Pair')
                name=f'{i+1:05d}-{label}'
                p=root/name;p.mkdir(exist_ok=True)
                w.writerow([name,i//n,*mat[i]])
                (p/'input.json').write_text(json.dumps(dict(seed=seed,group=i//n,profile=i%n,
                    mu_static=mat[i,0],mu_sliding=mat[i,1],surface_ratio=mat[i,2],rolling=mat[i,3],
                    radius_mm=r[i],peer_radius_mm=None if wall[i] else other[i],dt=DT,substeps=sub,steps=steps)))
                np.save(p/'trajectory.npy',states[:,i,:])
    return states

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('out')
    args=p.parse_args()
    for split,n in [('train',60),('valid',20),('test',30),('audit',50)]:
        a=simulate(split,n,out=args.out)
        print(split,a.shape)
