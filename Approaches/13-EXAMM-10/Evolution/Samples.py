"""Extract stratified 32-step particle trajectories from the dense DEM cases."""
import argparse
import csv
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np

L=32
K=224
SPLITS={'train':range(1,801),'valid':range(801,901),'test':range(901,1001)}

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def auxiliary(x):
    # Evolve a compact predictor of future motion in the observed directions.
    b=x[:,:,20:44].reshape(*x.shape[:2],8,3)
    d=x[:,:,-3:]
    u=b/np.maximum(.06,np.linalg.norm(b,axis=-1,keepdims=True))
    y=np.tanh((u*d[:,:,None,:]).sum(-1)*(.65*400/120))
    y[:,:,7]=np.where(np.linalg.norm(d,axis=-1)>.012,.8,-.8)
    return np.concatenate((x[:,:,:20],y),axis=2)


def transmission(x):
    """Kinematic receiver event, shared by DEM and MPM. Used only for labels and sampling."""
    own,peer,wall,d=(x[...,a:a+3] for a in (20,23,38,44))
    norm=lambda y: np.linalg.norm(y,axis=-1)
    p,t=norm(peer),norm(d)
    return ((norm(own)<=.012)&(p>.012)&(t>.012)&(norm(wall)<=1e-5)
            &((peer*d).sum(-1)>.5*p*t)&(x[...,1]>0))

def select(rows,rng):
    # Three disjoint temporal blocks per particle. Every grain is represented
    # once. Sample the remaining observations by event to keep rare collisions.
    peak=np.linalg.norm(rows[:,:,44:47],axis=-1).max(1)
    near=(rows[:,:,13]<.125)&(rows[:,:,18]>.001)
    dense=(rows[:,:,1]>.6).any(1)
    candidates=[('transmit',transmission(rows).any(1)),('tool',near.any(1)),('fast',peak>=.21),('impact',(peak>=.06)&dense),
                ('dense',dense),('rest',peak<=.012)]
    n=len(rows)//3
    keep=np.arange(n)+n*rng.integers(0,3,size=n)
    chosen=list(keep)
    available=np.ones(len(rows),bool)
    available[keep]=False
    labels=['particle']*len(keep)
    for cat,mask in candidates+[('fill',np.ones_like(available))]:
        pool=np.flatnonzero(mask&available)
        m=min(len(pool),K-len(chosen),K if cat=='fill' else 16)
        take=rng.choice(pool,m,replace=False)
        chosen.extend(take)
        available[take]=False
        labels.extend([cat]*m)
    assert len(set(chosen))==len(chosen)==K
    perm=rng.permutation(K)
    out=np.asarray(chosen)[perm]
    return out,np.asarray(labels)[perm],peak[out],near[out].any(1),dense[out]

def event(dll,folder,split):
    spec=json.loads((folder/'input.json').read_text())
    idx=int(folder.name.split('-')[0])
    rng=np.random.default_rng(14927+idx)
    T,N=spec['frames'],spec['grains']
    assert T==97 and N==144 and spec['split']==split and abs(spec['dt']-1/400)<1.e-7
    p=np.fromfile(folder/'particles.bin','<f4').reshape(T,N,4)
    poses=np.fromfile(folder/'pose.bin','<f4').reshape(T,5)
    boxes=np.asarray(spec['boxes'],dtype='<f4').reshape(-1,6)
    assert np.isfinite(p).all() and np.isfinite(poses).all() and np.isfinite(boxes).all()
    assert (p[:,:,3]>0).all() and (p[:,:,3]<=.00156501).all()
    windows=np.asarray([(start,i) for start in (0,32,64) for i in range(N)],np.int32)
    rows=np.full((len(windows),L,47),np.nan,'<f4')
    dll.extract(spec['half_x'],spec['half_z'],T,N,len(boxes),len(windows),
                *(v.ctypes.data for v in (p,poses,boxes,windows,rows)))
    assert np.isfinite(rows).all()
    keep,labels,peak,contact,dense=select(rows,rng)
    block=rows[keep]
    s=windows[keep]
    # Check both sides of the opportunity for an off-by-one frame error.
    starts=s[:,0,None]+np.arange(L)
    ids=s[:,1,None]
    expected=(p[starts+1,ids,:3]-p[starts,ids,:3])*1000
    assert np.array_equal(block[:,:,44:],expected)
    assert np.array_equal(block[:,:,20:23],(p[starts,ids,:3]-p[np.maximum(0,starts-1),ids,:3])*1000)
    return block,s,labels,peak,contact,dense

def wait_for(root,i,seconds):
    deadline=time.monotonic()+seconds
    while True:
        matches=list(root.glob(f'{i:04d}-*/input.json'))
        if matches:
            assert len(matches)==1
            return matches[0].parent
        if time.monotonic()>=deadline:
            raise FileNotFoundError(f'No completed scene {i:04d} in {root}')
        time.sleep(1.)

def prepare(a):
    a.out.mkdir(parents=True,exist_ok=True)
    dll=ct.CDLL(str(a.dll.resolve()))
    dll.extract.argtypes=[ct.c_float]*2+[ct.c_int]*4+[ct.c_void_p]*5
    dll.extract.restype=None
    for split,ids in SPLITS.items():
        final=a.out/(split+'.bin')
        if final.exists():
            raise FileExistsError(final)
        temp=a.out/(split+'.part')
        with temp.open('wb') as f,(a.out/(split+'-windows.csv')).open('w',newline='') as wf, \
                (a.out/(split+'-cases.csv')).open('w',newline='') as cf:
            wc=csv.writer(wf);cc=csv.writer(cf)
            wc.writerow(['index','folder','start','grain','stratum','peak_mm','tool','dense'])
            cc.writerow(['folder','start','count','tool','dense','rest','fast','input_sha256',
                         'particles_sha256','pose_sha256','tensor_sha256'])
            count=0
            for ordinal,i in enumerate(ids):
                folder=wait_for(a.data,i,a.wait)
                block,s,labels,peak,tool,dense=event(dll,folder,split)
                block.tofile(f)
                cc.writerow([folder.name,count,len(block),int(tool.sum()),int(dense.sum()),
                             int((peak<=.012).sum()),int((peak>=.21).sum()),
                             *[digest(folder/name) for name in ('input.json','particles.bin','pose.bin')],
                             hashlib.sha256(block.tobytes()).hexdigest()])
                for j,(start,grain) in enumerate(s):
                    wc.writerow([count+j,folder.name,start,grain,labels[j],float(peak[j]),int(tool[j]),int(dense[j])])
                count+=len(block)
                if ordinal%40==0 or ordinal+1==len(ids):
                    print(split,ordinal+1,'of',len(ids),'windows',count,flush=True)
        assert temp.stat().st_size==count*L*47*4
        os.replace(temp,final)
        print('Ready',final,count,digest(final),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--dll',type=Path,required=True)
    p.add_argument('--wait',type=int,default=0)
    prepare(p.parse_args())
