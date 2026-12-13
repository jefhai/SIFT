"""SI scoop measurements. Entire trajectories remain in their assigned split."""
import csv,hashlib
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
DATA=HERE.parent/'Data'
SEEDS=[6101,7393,8597]
ARMS=['Aware','Blind']
def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read_csv(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def load(split,data=DATA):
    episodes=[]
    for case in read_csv(data/'manifest.csv'):
        if case['split']!=split:
            continue
        folder=case['folder']
        groups=[]
        for row in read_csv(data/folder/'contacts.csv'):
            if int(row['step'])==0:
                groups.append([])
            assert groups and int(row['step'])==len(groups[-1])
            if groups[-1]:
                assert groups[-1][0]['episode']==row['episode']
            groups[-1].append(row)
        selected=range(len(groups))
        if split!='test':
            # Keep a balanced mix of impulsive and sustained releases.
            n=10 if split=='train' else 16
            if len(groups)>n:
                keep=[]
                for choices in ([i for i,g in enumerate(groups) if len(g)==1],
                                [i for i,g in enumerate(groups) if len(g)>1]):
                    k=min(len(choices),n//2)
                    keep.extend(choices[int((i+.5)*len(choices)/k)] for i in range(k))
                rest=[i for i in range(len(groups)) if i not in keep]
                k=n-len(keep)
                keep.extend(rest[int((i+.5)*len(rest)/k)] for i in range(k))
                selected=sorted(keep)
        for gid in selected:
            seq=groups[gid] if split=='test' else groups[gid][:16]
            obs=np.array([[float(r[k]) for r in seq] for k in
                         'dt r mass gap ny approach slip angular clearance packing pressure mu jn jt'.split()])
            dt,r,m,gap,ny,u,s,w,c,z,p,mu,jn,jt=obs
            assert np.isfinite(obs).all() and np.all((dt>0)&(r>0)&(m>0)&(mu>0))
            assert (r==r[0]).all() and (mu==mu[0]).all()
            x=np.stack([r/.0016,dt*480.,mu,np.clip(gap/r,-2.,2.),np.clip(3*u,-3.,3.),np.minimum(3*s,3.),
                        ny,np.minimum(w*.15,3.),np.minimum(c/.010,2.),np.minimum(z/8.,2.),np.minimum(p*4.,2.)],1)
            d=np.maximum(-gap,0.)
            base=np.maximum(0.,1.035*u+.10*d/dt)
            cap=np.maximum(0.,u+np.sqrt(u*u+220*d*d/m))
            # Learn only the identifiable, feasible part of the correction.
            n=np.divide(np.minimum(cap,jn/m),base,out=np.ones_like(base),where=base>1e-10)
            t=np.divide(np.minimum(jt/m,mu*np.minimum(cap,jn/m)),s/3.5,out=np.ones_like(s),where=s>1e-10)
            y=np.clip(np.stack([(n-1.)/.35,(t-1.)/.5],1),-1.,1.)
            a=np.stack([dt,gap,u,s,m,mu,jn,jt],1)
            episodes.append((folder,gid,seq[0]['episode'],x,y,a,obs.T))
    assert episodes
    return episodes
def write_dataset(path,samples,blind):
    with path.open('w',newline='\n') as f:
        for _,_,_,x,y,a,_ in samples:
            v=x.copy()
            if blind:
                v[:,[3,6,8]]=0
            np.savetxt(f,np.column_stack([np.arange(len(v)),v,y,a]),fmt=['%d']+['%.17g']*21)
def metrics(samples,raw):
    dt,gap,u,s,m,mu,jn,jt=np.concatenate([r[5] for r in samples]).T
    d=np.maximum(-gap,0.)
    base=np.maximum(0.,1.035*u+.10*d/dt)
    cap=np.maximum(0.,u+np.sqrt(u*u+220*d*d/m))
    assert len(raw)==len(m) and np.isfinite(raw).all() and np.abs(raw).max()<1.00001
    n=np.minimum(cap,base*(1.+.35*raw[:,0]))
    t=np.minimum(n*mu,(s/3.5)*(1.+.5*raw[:,1]))
    assert (n>=-1.e-14).all() and (t>=-1.e-14).all() and (t<=mu*n+1.e-14).all()
    dn=m*n-jn;ds=m*t-jt
    def work(a,b):
        return m*(-a*u-b*s+.5*(a*a+3.5*b*b))
    en=np.abs(work(n,t)-work(jn/m,jt/m))
    dr=[];k=0
    for row in samples:
        du=dd=0.
        for i in range(len(row[3])):
            if i%8==0:
                du=dd=0.
            du-=dn[k]/m[k]
            dd+=du*dt[k]
            dr.append(dd)
            k+=1
    return dict(rows=k,episodes=len(samples),normal_nNs=1.e9*abs(dn).mean(),
                tangent_nNs=1.e9*abs(ds).mean(),combined_nNs=1.e9*np.hypot(dn,ds).mean(),
                wall_frame_nJ=1.e9*en.mean(),normal_path_um=1.e6*np.abs(dr).mean(),
                excess_depth_um=1.e6*np.maximum(dr,0).mean(),missed=int(((n==0)&(jn>0)).sum()))
