"""CPU model and data contract shared by training and held-out scoring."""
from pathlib import Path
import os,csv,json,sys,ctypes as ct,time,hashlib
from concurrent.futures import ThreadPoolExecutor
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
here=Path(__file__).resolve().parent
v10=here.parents[1]/'13-EXAMM-10'
v11=here.parents[1]/'14-EXAMM-11'
sys.path.insert(0,str(v10.parent/'09-EXAMM-6'/'Paper'))
from records import decode,sha256
class Relay:
    def __init__(self,work):
        self.lib=ct.CDLL(str((work/'Relay.dll').resolve()))
        self.lib.predict.argtypes=[ct.c_int]*4+[ct.c_void_p]*3
        self.lib.predict.restype=ct.c_int
    def __call__(self,x,m,steps,layers):
        n,d=x.shape[1:]
        m=np.asarray(m,'f',order='C')
        assert x.dtype==np.float32 and x.flags.c_contiguous and m.shape==(28,)
        out=np.empty((steps+1,n,d),np.float32)
        out[0]=x[1]
        code=self.lib.predict(d,n,steps,layers,x.ctypes.data,m.ctypes.data,out[1:].ctypes.data)
        return None if code else out

def sequence(root,d,split):
    assert split in ('train','valid')
    result=[]
    with (v10/'MPM'/'index.csv').open() as f:
        for line in csv.DictReader(f):
            if line['split']!=split or int(line['folder'][0])!=d:continue
            path=root/line['source'].replace('/','-')
            with path.open('rb') as src:
                src.seek(int(line['offset']))
                raw=src.read(int(line['size']))
            assert hashlib.sha256(raw).hexdigest()==line['sha256']
            result.append((line['folder'],decode(raw,d)))
    return result

def initial(d,layers):
    drift=json.loads((v11/'Sand'/'Results'/f'fixed{d}.json').read_text())['weights']
    return np.array([drift[0]**(1/layers),drift[1],.998,.5,4.,.995,1.25 if d==2 else 1.63,
          1088.,816.,1.01,.2 if d==2 else .5,1.,1.,.5,-.4,1.,.0,0.,0.,
          drift[2],drift[3],.60,-.43,.31,0.,0.,0.,0.])

def scores(y,x):
    if y is None:return np.full(7,100.)
    error=y[1:]-x[2:len(y)+1]
    dv=(np.diff(y,axis=0)-np.diff(x[1:len(y)+1],axis=0))*400
    rms=lambda a:np.sqrt((a*a).sum(-1).mean(-1))
    p=rms(error)
    v=rms(dv)
    drift=np.linalg.norm(error.mean(1),axis=-1)
    return np.array([p.mean(),p[-1],v.mean(),v[-1],drift.mean(),v[:20].mean(),v[:80].mean()])

def pilot(work,raw):
    model=Relay(work)
    with ThreadPoolExecutor(max_workers=7)as pool:
        for d in (2,3):
            train=sequence(raw,d,'train')
            def test(pair):
                k,j=pair
                key,x=train[j]
                start=time.time()
                y=model(x,initial(d,k),300,k)
                print(key,k,round(time.time()-start,2),scores(y,x),flush=True)
            list(pool.map(test,[(k,j)for k in ([10,14,18,22] if d==2 else [6,8,10,12]) for j in ([0,3,6,9] if d==2 else [0,8,10])]))
if __name__=='__main__':pilot(*map(Path,sys.argv[1:3]))
