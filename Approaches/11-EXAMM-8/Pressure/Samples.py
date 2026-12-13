"""Export disjoint owner windows using the ordinary EXAMM-8 feature extractor."""
from pathlib import Path
import ctypes as ct
import csv,json,hashlib,sys
import numpy as np
src=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
out=root/'Samples'
out.mkdir(exist_ok=True)
dll=ct.CDLL(str(Path(sys.argv[2]).resolve(strict=True)))
dll.extract.argtypes=[ct.c_int]*4+[ct.c_void_p]*5
dll.extract.restype=None
cases=sorted((root/'Raw').glob('1*-train'))
assert len(cases)==3
summary=[]
for folder,compression in zip(cases,[.12,.24,.35]):
    spec=json.loads((folder/'input.json').read_text())
    T,N=spec['frames'],spec['grains']
    assert spec['split']=='train' and T==33 and abs(spec['dt']-1/120)<1e-7
    p=np.fromfile(folder/'particles.bin',np.float32).reshape(T,N,4)
    poses=np.fromfile(folder/'pose.bin',np.float32).reshape(T,5)
    boxes=np.array(spec['boxes'],np.float32).reshape(-1,6)
    ok=np.fromfile(folder/'valid.bin',np.uint8).reshape(T,N)
    assert np.isfinite(p).all() and np.all(poses==poses[:1]) and poses[0,1]>.5
    rng=np.random.default_rng(7000+int(folder.name[:3]))
    windows=[]
    available=np.ones(N,bool)
    low=[]
    for start,num in [(0,3000),(1,3000),(8,600),(18,600)]:
        valid=available & ok[max(0,start-1):start+9].all(axis=0)
        bottom=(p[start,:,1]-p[start,:,3])<.003
        for band,count in [(bottom,num//4),(~bottom,num-num//4)]:
            ids=rng.choice(np.flatnonzero(valid&band),count,replace=False)
            available[ids]=False
            windows.extend((start,i) for i in ids)
            low.append(int(bottom[ids].sum()))
    samples=np.asarray(windows,np.int32)
    rows=np.zeros((len(samples),8,47),np.float32)
    dll.extract(T,N,len(boxes),len(samples),*[v.ctypes.data for v in (p,poses,boxes,samples,rows)])
    assert np.isfinite(rows).all() and len(set(samples[:,1]))==len(samples)
    time=samples[:,0,None]+np.arange(8)
    owner=samples[:,1,None]
    x=p[time,owner,:3]
    np.testing.assert_allclose(rows[:,:,44:],(p[time+1,owner,:3]-x)*1000,atol=1e-6)
    np.testing.assert_allclose(rows[:,:,20:23],(x-p[np.maximum(0,time-1),owner,:3])*1000,atol=1e-6)
    np.savez(out/(folder.name+'.npz'),rows=rows,samples=samples)
    motion=np.linalg.norm(rows[:,:,44:],axis=2)
    summary.append(dict(folder=folder.name,split='train',height_reduction=compression,
        full_grains=1850398,crop_grains=N,frames=T,windows=len(samples),bottom_windows=sum(low),
        mean_mm=motion.mean(),peak_mm=motion.max(),active_steps=int((motion>.04).sum()),
        mean_height_start_mm=1000*p[0,:,1].mean(),mean_height_end_mm=1000*p[-1,:,1].mean(),
        rows_sha256=hashlib.sha256(rows.tobytes()).hexdigest()))
    print(summary[-1],flush=True)
with (root/'summary.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(summary)
