"""Extract the four observations and a future displacement for binary supervision."""
from pathlib import Path
import ctypes as ct
import json,sys
import numpy as np
root=Path(sys.argv[1]).resolve()
dest=root/'Gate'
dll=ct.CDLL(str(dest/'Extract.dll'))
dll.gatherGate.argtypes=[ct.c_int]*3+[ct.c_void_p]*5
dll.gatherGate.restype=ct.c_int
for split,count in [('train',6),('valid',2)]:
    folders=sorted((root/'Teacher').glob('*-'+split))
    assert len(folders)==count
    for folder in folders:
        spec=json.loads((folder/'input.json').read_text())
        assert spec['split']==split and abs(spec['dt']-1/120)<1e-7
        t,n=spec['frames'],spec['grains']
        xyz=np.fromfile(folder/'particles.bin',np.float32).reshape(t,n,4)
        poses=np.fromfile(folder/'pose.bin',np.float32).reshape(t,5)
        boxes=np.array(spec['boxes'],np.float32).reshape(-1,6)
        valid=np.fromfile(folder/'valid.bin',np.uint8).reshape(t,n)
        rows=np.empty(((t-1)*n,5),np.float32)
        length=dll.gatherGate(t,n,len(boxes),*[v.ctypes.data for v in (xyz,poses,boxes,valid,rows)])
        assert 0<length<=len(rows)
        rows=rows[:length]
        assert np.isfinite(rows).all() and np.all(rows[:,1]>=rows[:,0])
        if split=='train':
            rng=np.random.default_rng(1701+int(folder.name[:3]))
            rows=rows[rng.choice(length,120000,replace=False)]
        print(folder.name,length,len(rows),np.mean(rows[:,4]>.04),flush=True)
        np.save(dest/(folder.name+'.npy'),rows)
        del xyz,rows,valid
