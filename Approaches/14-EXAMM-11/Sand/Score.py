"""One irreversible evaluation pass per fixed validation-selected decoder."""
from Fit import *
from Baseline import speed
from records import index_test,read_scene,SPLITS
from metrics import metrics,rmse,short_metrics
from concurrent.futures import as_completed
from shutil import copyfile

def check(work):
    locks={}
    for d in (2,3):
        path=work/f'fixed{d}.json'
        record=json.loads(path.read_text())
        assert record['dim']==d
        for key,p in [('source',here/'Relay.cpp'),('search',here/'Fit.py'),
                      ('hybrid',prev/'Train'/'Hybrid'/'motion.json'),
                      ('validation',work/f'valid{d}.csv'),('training',work/f'train{d}.csv'),
                      ('dll',work/'Relay.dll')]:
            assert sha256(p)==record[key],key
        with (work/f'valid{d}.csv').open() as f:valid=list(csv.DictReader(f))
        means={k:np.mean([float(r['loss']) for r in valid if r['candidate']==k])
               for k in sorted({r['candidate'] for r in valid})}
        assert record['candidate']==min(means,key=means.get)
        assert len(valid)==(50 if d==2 else 15)
        m=np.asarray(record['weights'],'f')
        assert np.array_equal(m,params(m[24:36]))
        locks[d]=m
    return locks

def score(work,data):
    fixed=check(work)
    out=work/'Scores'
    out.mkdir(exist_ok=True)
    model=Relay(work)
    jobs=[]
    hashes={}
    for d in (2,3):
        path,offsets=index_test(data,d)
        hashes[d]=SPLITS[d].sha256
        jobs.extend((d,i+1,path,offset)for i,offset in enumerate(offsets))
    assert len(jobs)==130
    jobs.sort(key=lambda a:-a[-1][1])
    def replay(job):
        d,j,path,offset=job
        cache=out/f'{d}-{j:03d}.json'
        fingerprint=sha256(work/f'fixed{d}.json')
        if cache.exists():
            saved=json.loads(cache.read_text())
            assert saved['weight_digest']==fingerprint
            return saved
        x=read_scene(path,offset,d)
        s=time.perf_counter()
        y=model(x[:2],fixed[d],300)
        elapsed=time.perf_counter()-s
        assert y is not None and np.isfinite(y).all()
        truth=x[1:]
        row=metrics(y,truth)
        v=speed(y,truth)
        y_error=rmse(y,truth)
        bad=((y<0)|(y>(.8 if d==2 else .6))).any(-1)
        row.update(dim=d,trajectory=j,particles=len(x[0]),
                   velocity_rmse=float(v.mean()),last_velocity_rmse=float(v[-1]),
                   static_ids=int((y[-1]==y[-2]).all(-1).sum()),
                   outside_ids=int(bad.any(0).sum()),wall_s=elapsed)
        if d==2:
            windows=[]
            for t in range(0,300,20):
                z=model(x[t:t+2],fixed[d],20)
                windows.append(rmse(z,x[t+1:t+22]))
            row.update(short_metrics(np.stack(windows)))
        saved=dict(weight_digest=fingerprint,row=row,position=y_error[1:].tolist(),speed=v.tolist())
        cache.write_text(json.dumps(saved))
        return saved
    count=0
    scenes=[]
    with ThreadPoolExecutor(max_workers=2) as workers:
        for future in as_completed([workers.submit(replay,j)for j in jobs]):
            scenes.append(future.result())
            count+=1
            if count%10==0:print('Replayed',count,flush=True)
    results=here/'Results'
    results.mkdir(exist_ok=True)
    for d in (2,3):
        subset=sorted([s for s in scenes if s['row']['dim']==d],key=lambda s:s['row']['trajectory'])
        rows=[s['row'] for s in subset]
        with (results/f'trajectories{d}.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        with (results/f'curves{d}.csv').open('w',newline='') as f:
            writer=csv.writer(f,lineterminator='\n')
            writer.writerow(['step','position_rmse_m','velocity_rmse_m_s'])
            for k,(p,v) in enumerate(zip(*[np.mean([r[key] for r in subset],axis=0) for key in ['position','speed']])):
                writer.writerow([k+1,p,v])
        print('Frozen',d,'mean roll, final, velocity',*[np.mean([r[k] for r in rows]) for k in ('roll_avg','final','velocity_rmse')])
        for name in (f'fixed{d}.json',f'valid{d}.csv',f'train{d}.csv'):
            copyfile(work/name,results/name)
    check(work)
    (results/'test-hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')

if __name__=='__main__':score(*map(Path,sys.argv[1:3]))
