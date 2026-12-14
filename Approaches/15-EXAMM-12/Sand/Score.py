"""One official test pass after freezing both validation winners."""
from Refine import *
from records import index_test,read_scene,SPLITS,check_sizes
from metrics import metrics,rmse,short_metrics
from concurrent.futures import as_completed
from shutil import copyfile

def speed(y,x):
    return np.sqrt((((np.diff(y,axis=0)-np.diff(x,axis=0))/.0025)**2).sum(-1).mean(-1))

def check(work):
    fixed={}
    for d in (2,3):
        old,_,_=stage_one(work,d)
        source=json.loads((work/f'locked{d}.json').read_text())
        assert source['dim']==d and source['layers']==old['layers']
        for name,path in [('refinement',here/'Refine.py'),('training',work/f'refine{d}.csv'),
                          ('selection',work/f'choose{d}.csv'),('first_stage',work/f'fixed{d}.json')]:
            assert source[name]==sha256(path)
        seen={r['folder']for r in rows(v10/'MPM'/'index.csv')if r['split']=='train'and r['folder'][0]==str(d)}
        for name in ('train','refine'):
            records=rows(work/f'{name}{d}.csv')
            assert seen=={key for r in records for key in r['scenes'].split()}
        data=rows(work/f'choose{d}.csv')
        assert len(data)==14*(10 if d==2 else 3)
        vals=[r for r in data if r['eligible']=='1']
        costs={key:np.mean([float(r['loss'])for r in vals if r['candidate']==key])
               for key in dict.fromkeys(r['candidate'] for r in vals)}
        assert source['candidate']==min(costs,key=costs.get)
        selected=[r for r in vals if r['candidate']==source['candidate']]
        w=np.asarray(source['weights'],'f')
        assert all(np.array_equal(w,np.asarray([r[k]for k in names],'f')) for r in selected)
        fixed[d]=(w,source['layers'])
    return fixed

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
        fingerprint=sha256(work/f'locked{d}.json')
        if cache.exists():
            saved=json.loads(cache.read_text())
            assert saved['weight_digest']==fingerprint
            return saved
        x=read_scene(path,offset,d)
        s=time.perf_counter()
        y=model(x[:2],fixed[d][0],300,fixed[d][1])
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
                z=model(x[t:t+2],fixed[d][0],20,fixed[d][1])
                windows.append(rmse(z,x[t+1:t+22]))
            row.update(short_metrics(np.stack(windows)))
        saved=dict(weight_digest=fingerprint,row=row,position=y_error[1:].tolist(),speed=v.tolist())
        cache.write_text(json.dumps(saved))
        return saved
    count=0
    scenes=[]
    with ThreadPoolExecutor(max_workers=8) as workers:
        for future in as_completed([workers.submit(replay,j)for j in jobs]):
            scenes.append(future.result())
            count+=1
            if count%10==0:print('Replayed',count,flush=True)
    results=here/'Results'
    results.mkdir(exist_ok=True)
    for d in (2,3):
        subset=sorted([s for s in scenes if s['row']['dim']==d],key=lambda s:s['row']['trajectory'])
        rows=[s['row'] for s in subset]
        check_sizes(d,[r['particles'] for r in rows])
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
        for name in (f'locked{d}.json',f'fixed{d}.json',f'valid{d}.csv',f'train{d}.csv',f'refine{d}.csv',f'choose{d}.csv'):
            if (work/name).resolve()!=(results/name).resolve():copyfile(work/name,results/name)
    check(work)
    (results/'test-hashes.json').write_text(json.dumps(hashes,indent=2)+'\n')

if __name__=='__main__':score(*map(Path,sys.argv[1:3]))
