"""Second training sweep. Broaden the pressure and shear gate search.
Retain both branches for explicit comparison, never update on validation scores.
"""
from Fit import *
def rows(path):
    with path.open()as f:return list(csv.DictReader(f))

def stage_one(work,d):
    lock=json.loads((work/f'fixed{d}.json').read_text())
    assert lock['hashes']==hashes(work,d)
    rows1=rows(work/f'valid{d}.csv')
    candidates={}
    for r in rows1:
        if r['eligible']=='1':candidates[r['candidate']]=np.asarray([float(r[k])for k in names])
    return lock,rows1,candidates

def refine(work,raw,d,pool):
    lock,old,candidates=stage_one(work,d)
    model=Relay(work)
    layers=lock['layers']
    n=7 if d==2 else 2
    cycles=6 if d==2 else 8
    start=time.time()
    train=sequence(raw,d,'train')
    idx=np.arange(len(train))
    rng=np.random.default_rng(8380+d)
    rng.shuffle(idx)
    order=np.resize(idx,n*cycles)
    seed=initial(d,layers)
    seed[18]=3
    seed[24:]=[.20,.002,.07,-.10]
    seed[12]=1
    seed[5]=.999
    lo=seed-3*sig;hi=seed+3*sig
    lo[17:19]=[-.20,0]
    hi[[2,5,6,12,17,18,20]]=[1,1,2.1,1.,1.5,3.,.99]
    lo[25]=0.
    champion=seed.copy();center=seed.copy()
    # First generation probes a factorial design. The first-stage 180-step
    # winner and parent are training-derived controls in every generation.
    parent=candidates[f'elite{cycles}']
    archive=[]
    with (work/f'refine{d}.csv').open('w',newline='')as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow(['generation','candidate','scenes','steps','loss',*fields,*names])
        for gen in range(cycles):
            selected=order[gen*n:(gen+1)*n]
            cases=[train[j]for j in selected]
            steps=300 if d==2 else (210 if gen<cycles-2 else 300)
            if not gen:
                cand=np.tile(seed,(8,1))
                for i in range(6):
                    cand[i,6]*=(.98,1.07,1.16)[i%3]
                    cand[i,17]=(.45,1.05)[i//3]
                cand[6]=parent
                cand[7]=candidates[f'mean{cycles}']
            else:
                dev=sig*(.26 if gen<cycles/2 else .13)
                dev[17]=.23 if gen<cycles/2 else .12
                dev[6]=.047 if gen<cycles/2 else .02
                cand=center+dev*rng.standard_normal((8,28))
                cand[0]=champion
                cand[1]=center
                cand[2]=parent
                cand[3:,18]=[int(center[18])^int(rng.choice(4,p=[.55,.20,.20,.05])) for _ in range(5)]
            cand=np.clip(cand,lo,hi)
            def judge(pair):
                k,i=pair
                x=cases[i][1]
                return scores(model(x[:2],cand[k],steps,layers),x)
            observed=list(pool.map(judge,[(k,i)for k in range(len(cand))for i in range(n)]))
            measures=np.array(observed).reshape(len(cand),n,-1).mean(1)
            losses=np.array([objective(s)for s in measures])
            for k in range(len(cand)):
                log.writerow([gen+1,k,' '.join(key for key,_ in cases),steps,losses[k],*measures[k],*cand[k]])
            f.flush()
            top=cand[losses.argsort()[:3]]
            champion=top[0].copy()
            center=np.average(top,axis=0,weights=[.60,.26,.14])
            center[18]=champion[18]
            if gen+1 in (cycles//2,cycles):
                archive.extend([(f'refinedElite{gen+1}',champion.copy()),(f'refinedMean{gen+1}',center.copy())])
            print('Refine',d,gen+1,float(losses.min()),float(champion[17]),float(champion[6]),round(time.time()-start,2),flush=True)
    del train
    valid=sequence(raw,d,'valid')
    with (work/f'choose{d}.csv').open('w',newline='')as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow(old[0].keys())
        previous=[r for r in old if r['eligible']=='1']
        log.writerows(r.values()for r in previous)
        choices={key:np.mean([float(r['loss'])for r in previous if r['candidate']==key]) for key in candidates}
        def test(models,eligible):
            def check(pair):
                i,k=pair
                label,m=models[i]
                key,x=valid[k]
                s=scores(model(x[:2],m,300,layers),x)
                return [label,key,eligible,objective(s),*s,*m]
            checks=list(pool.map(check,[(i,k) for i in range(len(models))for k in range(len(valid))]))
            log.writerows(checks);f.flush()
            return {key:np.mean([float(r[3]) for r in checks if r[0]==key]) for key,m in models}
        choices.update(test(archive,1))
        candidates.update(archive)
        key=min(choices,key=choices.get)
        print('Chosen',d,key,choices,round(time.time()-start,2),flush=True)
        winner=candidates[key]
        zero=winner.copy();zero[[5,12,20]]=0
        no_gain=winner.copy();no_gain[24:]=0
        no_loop=winner.copy();no_loop[20]=0
        log.writerows(r.values()for r in old if r['candidate']=='prior')
        if key==lock['candidate']:
            log.writerows(r.values()for r in old if r['candidate']in ('no_history','no_gain','no_loop'))
        else:
            test([('no_history',zero),('no_gain',no_gain),('no_loop',no_loop)],0)
    final=dict(dim=d,layers=layers,candidate=key,weights=winner.astype('f').tolist(),
               refinement=sha256(here/'Refine.py'),training=sha256(work/f'refine{d}.csv'),
               selection=sha256(work/f'choose{d}.csv'),first_stage=sha256(work/f'fixed{d}.json'),parameters=names)
    (work/f'locked{d}.json').write_text(json.dumps(final,indent=2)+'\n')
    print('Frozen',d,key,round(time.time()-start,2),flush=True)

if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=8)as pool:
        for d in (2,3):refine(Path(sys.argv[1]),Path(sys.argv[2]),d,pool)
