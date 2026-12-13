"""Index coarse-interval episodes and analytically decode bounded corrections."""
import csv
import hashlib
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT/'Data'
SEEDS = [5021, 6451, 8933]
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as file:
        return list(csv.DictReader(file))

def load(split, cap=None, data=DATA):
    episodes = []
    for case in read_csv(data/'manifest.csv'):
        if case['split'] != split:
            continue
        folder = case['folder']
        path = data/folder/'impulses.csv'
        source = read_csv(path)
        groups = []
        for row in source:
            if int(row['step']) == 0:
                groups.append([])
            assert int(row['step']) == len(groups[-1])
            if groups[-1]:
                assert row['pair'] == groups[-1][0]['pair']
            groups[-1].append(row)
        # Even coverage in two strata protects short impacts and persistent loads.
        if cap and len(groups)>cap:
            keep = []
            for candidates in ([i for i,g in enumerate(groups) if len(g)==1],
                               [i for i,g in enumerate(groups) if len(g)>1]):
                k = min(cap//2,len(candidates))
                keep.extend(candidates[int((j+.5)*len(candidates)/k)] for j in range(k))
            missing = [i for i in range(len(groups)) if i not in keep]
            k = min(cap-len(keep),len(missing))
            keep.extend(missing[int((j+.5)*len(missing)/k)] for j in range(k))
            selected = sorted(keep)
        else:
            selected = range(len(groups))
        for gid in selected:
            group = groups[gid]
            # The full blind audit always uses every record.
            if cap:
                group = group[:16]
            a = np.array([[float(r[field]) for r in group] for field in
                          'dt ra rb mred depth approach slip kn kt zn zt mu jn jt js xi1 xi2'.split()])
            assert np.isfinite(a).all()
            dt,ra,rb,m,d,u,s,kn,kt,zn,zt,mu,jn,jt,js,xi1,xi2=a
            assert (dt>0).all() and (m>0).all() and (s>=-1e-12).all()
            d = np.maximum(d,0)
            x=np.stack([ra/.0016,rb/.0016,m/.000013,np.minimum(2,8*d/dt),
                        np.clip(4*u,-3,3),np.minimum(3,4*s),kn/300,kt/300,zn/.25,dt*480,mu],1)
            mt=m/3.5
            drag=kt*dt+2*zt*np.sqrt(kt*m)
            scale=-mt*dt/(mt+dt*drag)
            t=scale*(kt*xi1+drag*s)
            b=scale*kt*xi2
            a=m*np.maximum(0,1.25*u+np.minimum(.08,.2*d/dt))
            # Targets invert the feasible scalar range. Zero-work inputs
            # have no identifiable multiplicative gain and use neutral zero.
            limit=m*np.maximum(0,u+np.sqrt(u*u+kn/m*d*d))
            norm=np.divide(np.minimum(jn,limit),a,out=np.ones_like(m),where=a>1e-14)
            shear=np.divide(jt*t+js*b,t*t+b*b,out=np.ones_like(m),where=t*t+b*b>1e-28)
            y=np.clip(np.stack([(norm-1)/.35,(shear-1)/.5],1),-1.,1.)
            physical=np.stack([dt,d,u,s,m,kn,mu,t,b,jn,jt,js],1)
            episodes.append((folder,gid,group[0]['pair'],x,y,physical))
    assert episodes
    return episodes

def write_dataset(path,samples,targets=None):
    offset=0
    with path.open('w',newline='\n') as f:
        for _,_,_,x,y,p in samples:
            if targets is not None:
                y=targets[offset:offset+len(x)]
            offset+=len(x)
            np.savetxt(f,np.column_stack([np.arange(len(x)),x,y,p]),fmt=['%d']+['%.17g']*25)
    assert targets is None or offset==len(targets)

def metrics(samples,latent):
    p=np.concatenate([row[5] for row in samples])
    assert len(latent)==len(p) and np.isfinite(latent).all() and np.abs(latent).max()<=1.000001
    dt,d,u,s,m,kn,mu,t,b,jn,jt,js=p.T
    cap=m*np.maximum(0,u+np.sqrt(u*u+kn/m*d*d))
    j=np.minimum(cap,m*np.maximum(0,1.25*u+np.minimum(.08,.2*d/dt))*(1+.35*latent[:,0]))
    q=np.minimum(1+.50*latent[:,1],mu*j/np.maximum(np.hypot(t,b),1.e-30))
    t,b=t*q,b*q
    assert (np.hypot(t,b)<=mu*j+1e-15).all() and (j>=0).all()
    def work(a,b,c):
        return -a*u+b*s+.5*(a*a+3.5*(b*b+c*c))/m
    dn=np.abs(j-jn)
    ds=np.hypot(t-jt,b-js)
    de=np.abs(work(j,t,b)-work(jn,jt,js))
    # Advance a normal coordinate perturbation on the reference contact path.
    # External acceleration is common to both paths. Restart after 8 ticks.
    depth_error=[]
    du=dd=0.
    offset=0
    for _,_,_,x,*_ in samples:
        for i in range(len(x)):
            if i%8==0:
                du=dd=0.
            du-=(j[offset]-jn[offset])/m[offset]
            dd+=du*dt[offset]
            depth_error.append(dd)
            offset+=1
    err=np.array(depth_error)
    return dict(rows=len(j),episodes=len(samples),normal_nNs=1e9*dn.mean(),shear_nNs=1e9*ds.mean(),
                vector_nNs=1e9*np.hypot(dn,ds).mean(),pair_energy_nJ=1e9*de.mean(),
                normal_path_um=1e6*np.abs(err).mean(),excess_depth_um=1e6*np.maximum(err,0).mean(),
                active=int((j>0).sum()),missed=int(((j==0)&(jn>0)).sum()))
