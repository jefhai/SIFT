"""Publish a fixed validation trajectory from an independent CPU process."""
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import argparse,base64,json,time,subprocess,sys
import numpy as np

def publish(path,callback,obj):
    temp=path.with_suffix('.tmp')
    temp.write_text('window.'+callback+'('+json.dumps(obj,separators=(',',':'))+');\n',encoding='ascii',newline='\n')
    for attempt in range(10):
        try:
            os.replace(temp,path)
            return
        except PermissionError:
            time.sleep(.05)
    raise PermissionError(path)

def launch(data,queue,page,kind):
    queue.mkdir(parents=True,exist_ok=False)
    return subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'worker',str(data),str(queue),str(page),kind],
                            creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name=='nt' else 0)

def close(queue,worker):
    (queue/'done').touch()
    if worker.wait():raise RuntimeError('Training outputs preserved, preview worker failed')

def worker(data,queue,page,kind):
    directory=page/'Previews'
    directory.mkdir(exist_ok=True)
    index={'kind':kind,'frames':61,'2':[],'3':[]}
    sources={}
    def save(key,xyz,d):
        # One packed little-endian word per point, ten bits per axis.
        # Use the same stable IDs and time indices for target and forecast.
        points=np.rint(np.clip(xyz/(.8 if d==2 else .6),0,1)*1023).astype('<u4')
        raw=points[:,:,0] | (points[:,:,1]<<10) | (points[:,:,2]<<20)
        publish(directory/(key+'.js'),'siftClip',dict(key=key,count=raw.shape[1],
                packed=base64.b64encode(raw.astype('<u4').tobytes()).decode('ascii')))
    for d in (2,3):
        p=data/'valid'/f'D{d}-1.bin'
        _,i,n,t=np.fromfile(p,'<u4',count=4)
        assert i==1 and t==302
        xyz=np.memmap(p,'<f4','r',offset=16,shape=(302,n,4))
        ids=np.arange(n) if d==2 else np.random.default_rng(14001).choice(n,1900,replace=False)
        ref=xyz[1::5,ids,:3].copy()
        ref[:,:,:d]-=(.1 if d==2 else .2)
        sources[d]=(n,ids,ref)
        save(f'D{d}-ref',ref,d)
    publish(page/'Clips.js','siftIndex',index)
    while True:
        finished=(queue/'done').exists()
        work=sorted(queue.glob('D*-*.raw'),key=lambda p:p.stat().st_mtime)
        for path in work:
            d,g=map(int,path.stem[1:].split('-'))
            n,ids,ref=sources[d]
            prediction=np.memmap(path,'<f4','r',shape=(300,n,4))
            sampled=prediction[4::5,ids,:3].copy()
            del prediction
            if not np.isfinite(sampled).all():raise ValueError(path)
            save(path.stem,np.concatenate([ref[:1],sampled]),d)
            index[str(d)].append(g)
            index[str(d)].sort()
            publish(page/'Clips.js','siftIndex',index)
            path.unlink()
        if finished:break
        time.sleep(.35)

def replay(args):
    # Recover previews for a run completed before recording was enabled.
    # Always read locked validation winners. No search, scoring or reselection.
    from Fit import GPU,csv
    bg=launch(args.data,args.queue,args.page,'replay')
    try:
        for d in (2,3):
            weights=json.loads((args.initial/f'D{d}'/'Selected.json').read_text())['genome']
            with (args.results/f'D{d}'/'Candidates.csv').open() as f:
                winners=[(int(row['generation']),json.loads(row['genome'])) for row in csv.DictReader(f)]
            gpu=GPU(args.bin,args.data,d,queue=args.queue)
            try:
                for generation,w in [(0,weights)]+winners:
                    gpu.run('valid',1,300,w,capture=generation)
            finally:gpu.finish()
    finally:close(args.queue,bg)

if __name__=='__main__':
    if sys.argv[1]=='worker':worker(*map(Path,sys.argv[2:5]),sys.argv[5])
    else:
        parser=argparse.ArgumentParser()
        for k in ('bin','data','initial','results','queue','page'):parser.add_argument(k,type=Path)
        replay(parser.parse_args())
