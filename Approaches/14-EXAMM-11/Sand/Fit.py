"""Closed-loop decoder search. Only the previously indexed training prefix is read."""
import os,sys,csv,json,ctypes as ct,hashlib,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
here=Path(__file__).resolve().parent
prev=here.parents[1]/'13-EXAMM-10'
sys.path.insert(0,str(prev.parent/'09-EXAMM-6'/'Paper'))
from records import decode,sha256
class Relay:
    def __init__(self,work):
        self.lib=ct.CDLL(str((work/'Relay.dll').resolve()))
        self.lib.predict.argtypes=[ct.c_int]*3+[ct.c_void_p]*3
        self.lib.predict.restype=ct.c_int
    def __call__(self,x,m,steps):
        n,d=x.shape[1:]
        assert x.dtype==np.float32 and x.flags.c_contiguous and m.shape==(56,) and m.dtype==np.float32
        out=np.empty((steps+1,n,d),np.float32)
        out[0]=x[1]
        code=self.lib.predict(d,n,steps,x.ctypes.data,m.ctypes.data,out[1:].ctypes.data)
        return None if code else out

def sequence(root,d,split):
    assert split in ('train','valid')
    result=[]
    with (prev/'MPM'/'index.csv').open() as f:
        for line in csv.DictReader(f):
            if line['split']!=split or int(line['folder'][0])!=d:continue
            path=root/line['source'].replace('/','-')
            with path.open('rb') as src:
                src.seek(int(line['offset']))
                raw=src.read(int(line['size']))
            assert hashlib.sha256(raw).hexdigest()==line['sha256']
            result.append((line['folder'],decode(raw,d)))
    return result

def params(dec):
    g=json.loads((prev/'Train'/'Hybrid'/'motion.json').read_text())
    assert 21 in g['state']
    bias=[a['bias'] for a in g['nodes'][:20]]
    assert [a['input'] for a in g['nodes'][:20]]==list(range(20))
    w=[e for e in g['edges'] if e['dst']==21]
    assert [e['src'] for e in w]==[*range(20),21] and w[-1]['lag']==1
    values=[*g['drift'],g['nodes'][21]['bias'],w[-1]['weight'],*[e['weight'] for e in w[:-1]],*dec,*bias]
    return np.asarray(values,'f')

def scores(y,x):
    if y is None:return np.full(6,100.)
    error=y[1:]-x[2:len(y)+1]
    dv=(np.diff(y,axis=0)-np.diff(x[1:len(y)+1],axis=0))*400
    rms=lambda a:np.sqrt((a*a).sum(-1).mean(-1))
    p=rms(error)
    v=rms(dv)
    drift=np.linalg.norm(error.mean(1),axis=-1)
    return np.array([p.mean(),p[-1],v.mean(),v[-1],drift.mean(),np.sqrt((np.diff(y,axis=0)**2).sum(-1).mean())*400])

def cost(s):
    return s[0]+.16*s[1]+.03*s[2]+.006*s[3]+.4*s[4]

init=np.array([1.90,.30,2.68,.13,.13,.35,.68,.95,.64,.9,.999, .075])
dev=np.array([.12,.090,.30,.06,.08,.12,.23,.09,.22,.35,.0015,.16])
lo=np.array([1.35,.06,2.1,.005,.00,.12,.20,.6,.10,.15,.994,-.5])
hi=np.array([2.10,.64,3.42,.40,.48,1.,1.50,1.20,1.,2.5,1.00015,.5])

def pilot(work,raw):
    model=Relay(work)
    for d in (2,3):
        cases=sequence(raw,d,'train')
        for tag,x in sorted(cases,key=lambda a:len(a[1][0]))[:2]:
            start=time.time()
            pred=model(x,params(init),300)
            print(tag,x.shape[1],round(time.time()-start,2),scores(pred,x),flush=True)

def fit(work,raw):
    model=Relay(work)
    with ThreadPoolExecutor(max_workers=2) as workers:
        for d in (2,3):
            train=sequence(raw,d,'train')
            rng=np.random.default_rng(410289+d)
            generations=12 if d==2 else 10
            population=10 if d==2 else 8
            mean=init.copy()
            sigma=dev.copy()
            best=mean.copy()
            archive=[('initial',init.copy())]
            start=time.time()
            with (work/f'train{d}.csv').open('w',newline='') as f:
                log=csv.writer(f,lineterminator='\n')
                log.writerow(['generation','candidate','scenes','steps','loss','position','final','velocity','last_velocity','com','speed',*[f'p{i}'for i in range(12)]])
                for gen in range(generations):
                    n=5 if d==2 else 2
                    chosen=rng.choice(len(train),n,replace=False)
                    ids=[train[j] for j in chosen]
                    horizon=160 if gen<generations//2 else 240
                    candidates=np.clip(mean+sigma*rng.normal(size=(population,12)),lo,hi)
                    candidates[0]=mean
                    candidates[1]=best
                    def judge(dec):
                        w=params(dec)
                        return np.mean([scores(model(x,w,horizon),x) for _,x in ids],axis=0)
                    measures=list(workers.map(judge,candidates))
                    objective=np.array(list(map(cost,measures)))
                    for k in range(population):
                        log.writerow([gen+1,k,' '.join(key for key,_ in ids),horizon,objective[k],*measures[k],*candidates[k]])
                    f.flush()
                    top=candidates[objective.argsort()[:3]]
                    best=top[0].copy()
                    mean=.18*mean+.82*np.average(top,axis=0,weights=[.5,.3,.2])
                    sigma=np.maximum(.15*dev,.55*sigma+.45*top.std(0))
                    if gen+1 in (generations//2,generations):
                        archive.extend([(f'mean{gen+1}',mean.copy()),(f'best{gen+1}',best.copy())])
                    print('Search',d,gen+1,round(float(objective.min()),5),round(time.time()-start,1),flush=True)
            del train
            valid=sequence(raw,d,'valid')
            candidates=[params(dec) for _,dec in archive]
            def check(pair):
                j,i=pair
                key,x=valid[i]
                score=scores(model(x,candidates[j],300),x)
                return [archive[j][0],key,cost(score),*score]
            rows=list(workers.map(check,[(j,i) for j in range(len(candidates)) for i in range(len(valid))]))
            with (work/f'valid{d}.csv').open('w',newline='') as f:
                log=csv.writer(f,lineterminator='\n')
                log.writerow(['candidate','scene','loss','position','final','velocity','last_velocity','com','speed'])
                log.writerows(rows)
            avg=[np.mean([row[2:]for row in rows if row[0]==name],axis=0)for name,_ in archive]
            choice=int(np.argmin([s[0]for s in avg]))
            lock=dict(dim=d,candidate=archive[choice][0],weights=candidates[choice].tolist(),
                      source=sha256(here/'Relay.cpp'),hybrid=sha256(prev/'Train'/'Hybrid'/'motion.json'),
                      search=sha256(here/'Fit.py'),validation=sha256(work/f'valid{d}.csv'),
                      training=sha256(work/f'train{d}.csv'),dll=sha256(work/'Relay.dll'))
            (work/f'fixed{d}.json').write_text(json.dumps(lock,indent=2)+'\n')
            print('Validation',d,archive[choice][0],avg[choice],round(time.time()-start,1),flush=True)
            del valid
if __name__=='__main__':fit(*map(Path,sys.argv[1:3]))
