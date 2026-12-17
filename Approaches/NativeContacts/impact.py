"""Post-study EXAMM-17 impact refinement. CPU training, no runtime data."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import csv,json,shutil,sys
from prepare import np,fixtures,pack17,save
from compile_cell import compare,validate,metrics,shader,audit
from launch import launch

def impacts(seed,n):
    # Oblique impacts and decelerating slip on a grain or a plane. The normal
    # demand includes closure speed. No measured SIFT trajectories are labels.
    rng=np.random.default_rng(seed)
    a=fixtures(seed+1,n)
    t=np.arange(16)[:,None]
    def scale(lo,hi):return np.exp(rng.uniform(np.log(lo),np.log(hi),n))
    v=scale(.065,3.9)*np.exp(-t*scale(.18,3.))
    slip=scale(.002,3.6)*np.exp(-t*scale(.008,.7))
    spin=scale(.0002,1.9)*np.exp(-t*scale(.002,.4))
    a[:,:,7]=-rng.uniform(-.03,.35,n)*np.exp(-t*.45)
    a[:,:,8]=v
    a[:,:,9]=slip
    a[:,:,10]=spin
    a[:,:,11]=v*(1+a[:,:,3])+scale(.001,.08)
    return pack17(a)

def refine(root):
    work=root/'Impact'
    d=work/'data'/'17'
    d.mkdir(parents=True)
    (work/'17').mkdir()
    shutil.copyfile(root/'17/EXAMM.exe',work/'17/EXAMM.exe')
    shutil.copyfile(root/'data/17/schema.csv',d/'schema.csv')
    meta={}
    for name,seed,n in [('train',81760,6200),('valid',91760,1100)]:
        original=np.fromfile(root/f'data/17/{name}.bin','<f4').reshape(-1,16,15).transpose(1,0,2)
        data=np.concatenate([original,impacts(seed,n)],axis=1)
        order=np.random.default_rng(seed+2).permutation(data.shape[1])
        meta[name]=save(d,name,data[:,order])
    (d/'manifest.json').write_text(json.dumps(meta,indent=2))
    def fit(seed):
        dest=work/str(seed)
        dest.mkdir()
        resume=dest/'initial.bin'
        shutil.copyfile(root/'Final'/str(seed)/'pass3/winner.bin',resume)
        for i,rate in enumerate([.0008,.00023,.00007],1):
            output=dest/('step'+str(i))
            launch(work,17,output,seed+3000+i,12,0,4,0,0,rate,resume)
            resume=output/'winner.bin'
    with ThreadPoolExecutor(4) as pool:list(pool.map(fit,[17073,17090,17107,17124]))
    rank(root)

def rank(root):
    folder=root/'Impact'
    rows=[]
    for p in sorted(folder.glob('17*/step*/winner.json')):
        graph,delta=compare(p.parent)
        score,m=validate(graph,folder)
        old,_=validate(graph,root)
        rows.append(dict(run=p.parent.relative_to(root).as_posix(),score=score,original=old,native_delta=delta,**m))
    rows.sort(key=lambda r:r['score'])
    with (folder/'rank.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
    print(rows[0])

if __name__=='__main__':refine(Path(sys.argv[1]).resolve())
