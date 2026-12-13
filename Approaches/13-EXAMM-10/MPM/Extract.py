"""Index whole training records, holding out a deterministic subset of complete trajectories."""
import csv,ctypes as ct,sys,struct,hashlib,json
import numpy as np
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'09-EXAMM-6'/'Paper'))
from records import decode,sha256
base=Path(sys.argv[1]).resolve()/'MPM'
dll=ct.CDLL(str(base/'Window.dll'))
dll.sampleSand.argtypes=[ct.c_int]*3+[ct.c_void_p]*3
dll.sampleSand.restype=None
headers={'Sand':'7c6640fae3e5aeb4d61cc568712e1482e3bde693b15c36ac065a543c9fa0cd12',
         'Sand-3D':'564edbb6f81f3b1a9a641c1848b9653a9535e23849d17a46e76e93a8e4c18b01'}
files={k:(base/k).open('wb') for split in ('train','valid') for k in (split+'.bin',split+'.scale')}
meta=[]
starts={'train':0,'valid':0}
for d,stem in enumerate(headers,2):
    path=base/(stem+'-train.tfrecord')
    assert sha256(path)==headers[stem]
    count=0
    with path.open('rb') as f:
        while len(head:=f.read(12))==12:
            length,_=struct.unpack('<QI',head)
            offset=f.tell()
            if offset+length+4>path.stat().st_size:break
            raw=f.read(length)
            f.read(4)
            x=decode(raw,d)
            scale=.0036 if d==2 else .0068
            p=np.zeros((len(x),x.shape[1],3),np.float32)
            p[:,:,:d]=x/scale
            count+=1
            seed=98200+2000*d+count
            rng=np.random.default_rng(seed)
            split='valid' if count%5==0 else 'train'
            name=f'{d}D-{count:04}-{split}'
            n=x.shape[1]
            K=1536 if d==2 else 4096
            ids=rng.choice(269*n,size=K,replace=False)
            index=np.stack((1+ids//n,ids%n),1).astype(np.int32)
            rows=np.empty((K,32,47),dtype=np.float32)
            dll.sampleSand(d,n,K,p.ctypes.data,index.ctypes.data,rows.ctypes.data)
            assert np.isfinite(rows).all()
            t,i=index.T
            assert np.allclose(rows[:,0,-3:],p[t+1,i]-p[t,i],atol=2e-6)
            rows.tofile(files[split+'.bin'])
            np.full(K,scale*1000,np.float32).tofile(files[split+'.scale'])
            row=dict(folder=name,split=split,source=stem+'/train.tfrecord',index=count,
                     offset=offset,size=length,sha256=hashlib.sha256(raw).hexdigest(),particles=n,
                     length_mm=scale*1000,seed=seed,first_window=starts[split],windows=K)
            target=here/'Inputs'/name
            target.mkdir(parents=True,exist_ok=True)
            (target/'input.json').write_text(json.dumps(row,indent=2)+'\n')
            meta.append(row)
            starts[split]+=K
    print(stem,count,starts,flush=True)
for f in files.values():f.close()
assert len({r['sha256'] for r in meta})==len(meta)
with (here/'index.csv').open('w',newline='') as out:
    w=csv.DictWriter(out,fieldnames=list(meta[0]))
    w.writeheader();w.writerows(meta)
print(starts)
