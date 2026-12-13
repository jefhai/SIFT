"""Build eight-observation sequences with full local neighbourhoods."""
import ctypes as ct
import json
from pathlib import Path
import sys
import numpy as np

root=Path(sys.argv[1]).resolve()
out=root/'Samples'
out.mkdir(exist_ok=True)
dll=ct.CDLL(str(root/'Window.dll'))
dll.extract.argtypes=[ct.c_int]*4+[ct.c_void_p]*5
dll.extract.restype=None

def case(folder):
    spec=json.loads((folder/'input.json').read_text())
    T,N=spec['frames'],spec['grains']
    assert abs(spec['dt']-1/120)<1e-7
    rng=np.random.default_rng(int(folder.name[:3])+781)
    p=np.fromfile(folder/'particles.bin',np.float32).reshape(T,N,4)
    poses=np.fromfile(folder/'pose.bin',np.float32).reshape(T,5)
    boxes=np.array(spec['boxes'],np.float32).reshape(-1,6)
    ok=np.fromfile(folder/'valid.bin',np.uint8).reshape(T,N)
    # Stagger nonoverlapping blocks. Stratify on travel for rare impacts.
    movement=np.linalg.norm(np.diff(p[:,:,:3],axis=0),axis=2)*1000
    windows=[]
    for start in range(rng.integers(0,8),T-8,8):
        valid=ok[start:start+9].all(axis=0)
        travel=movement[start:start+8].max(axis=0)
        for lo,hi,num in [(-1,.04,90),(.04,.35,130),(.35,1.,175),(1.,2.,200),(2.,100.,250)]:
            ids=np.flatnonzero(valid & (travel>lo) & (travel<=hi))
            if len(ids):
                ids=rng.choice(ids,min(num,len(ids)),replace=False)
                windows.extend((start,i) for i in ids)
    a=np.asarray(windows,np.int32)
    x=np.zeros((len(a),8,47),np.float32)
    dll.extract(T,N,len(boxes),len(a),*[v.ctypes.data for v in (p,poses,boxes,a,x)])
    assert np.isfinite(x).all() and len(x)>100
    dest=out/f'{folder.name}.npz'
    np.savez(dest,rows=x,samples=a)
    print(folder.name,len(a),'windows, mean step mm',np.linalg.norm(x[:,:,-3:],axis=-1).mean(),flush=True)

def auxiliary(x):
    # Evolve a compact predictor of future motion in the observed directions.
    b=x[:,:,20:44].reshape(*x.shape[:2],8,3)
    d=x[:,:,-3:]
    u=b/np.maximum(.2,np.linalg.norm(b,axis=-1,keepdims=True))
    y=np.tanh((u*d[:,:,None,:]).sum(-1)*.65)
    y[:,:,7]=np.where(np.linalg.norm(d,axis=-1)>.04,.8,-.8)
    return np.concatenate((x[:,:,:20],y),axis=2)

if __name__=='__main__':
    for folder in sorted((root/'Teacher').glob('[0-9]*-*')):
        if (out/f'{folder.name}.npz').exists(): continue
        if not (folder/'input.json').is_file(): continue
        case(folder)
    for split,n,count in [('train',1024,6),('valid',384,2)]:
        group=sorted(out.glob(f'*-{split}.npz'))
        if len(group)==count:
            data=np.concatenate([np.load(f)['rows'] for f in group])
            rng=np.random.default_rng(281)
            auxiliary(data[rng.choice(len(data),n,replace=False)]).tofile(out/(split+'.bin'))
