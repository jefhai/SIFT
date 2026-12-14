"""Evolve the recurrent tensor decoder against training-only closed trajectories."""
from Engine import *
fields='position final velocity last_velocity com early20 early80'.split()
names='persistence drift affine gradient feedback lag threshold shear bulk normal slide stick retention spin curve traceIn extra coupling mask bias loop shearInput compressionInput voidInput gateOut affineOut normalOut pressureOut'.split()
# Normal mutations with correlated elite inheritance and two switchable links.
sig=np.array([.000006,.00038,.002,.014,.004,.004,.067,38.,38.,
              .014,.012,.024,.003,.15,.16,.015,.07,.18,0,
              .12,.18,.25,.25,.25,.12,.012,.14,.14])

def objective(s):
    return s[0]+.12*s[1]+.025*s[2]+.005*s[3]+.15*s[4]+.004*s[5]+.01*s[6]

def search(work,raw,d,pool):
    clock=time.time()
    train=sequence(raw,d,'train')
    layers=14 if d==2 else 10
    model=Relay(work)
    prior=initial(d,layers)
    rng=np.random.default_rng(120773+d)
    population=7
    n=7 if d==2 else 2
    cycles=6 if d==2 else 8
    assert len(train)==(41 if d==2 else 16)
    lo=prior-3*sig
    hi=prior+3*sig
    hi[[2,5,12,18,20]]=[1,1,1,3,.995]
    lo[25]=0
    mean=prior.copy()
    # The initial population receives live output paths. The decoupled
    # calibration prior appears only in the validation controls.
    mean[24:]=[.085,.006,-.08,.08]
    champion=mean.copy()
    spread=sig.copy()
    archive=[]
    with (work/f'train{d}.csv').open('w',newline='')as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow(['generation','candidate','scenes','starts','steps','loss',*fields,*names])
        for gen in range(2*cycles+3):
            if gen%cycles==0:order=list(rng.permutation(len(train)))
            if len(order)<n:order+=list(rng.choice([i for i in range(len(train))if i not in order],n-len(order),replace=False))
            chosen=order[:n];del order[:n]
            steps=180 if gen<cycles else (160 if gen<2*cycles else 300)
            starts=[0]*n
            if cycles<=gen<2*cycles:
                starts=[140 if (gen+j)%2 else int(rng.integers(1,121))for j in range(n)]
            cases=[(train[j][0],train[j][1][t:t+steps+2]) for j,t in zip(chosen,starts)]
            cand=mean+rng.normal(size=(population,28))*spread
            cand[:,18]=[int(mean[18])^int(rng.choice(4,p=[.43,.23,.23,.11])) for _ in cand]
            cand[0]=mean
            cand[1]=champion if gen else cand[1]
            cand=np.clip(cand,lo,hi)
            def judge(pair):
                i,k=pair
                x=cases[k][1]
                return scores(model(x[:2],cand[i],steps,layers),x)
            observed=list(pool.map(judge,[(i,k)for i in range(population)for k in range(n)]))
            measures=np.mean(np.array(observed).reshape(population,n,-1),1)
            losses=np.array([objective(s)for s in measures])
            for i in range(population):
                log.writerow([gen+1,i,' '.join(key for key,_ in cases),' '.join(map(str,starts)),
                              steps,losses[i],*measures[i],*cand[i]])
            f.flush()
            best=cand[losses.argsort()[:3]]
            champion=best[0].copy()
            mean=.12*mean+.88*np.average(best,axis=0,weights=[.53,.31,.16])
            mean[18]=champion[18]
            spread=np.maximum(.12*sig,.63*spread+.37*best.std(axis=0))
            if gen+1 in (cycles,2*cycles,2*cycles+3):
                archive.append((f'mean{gen+1}',mean.copy()))
                archive.append((f'elite{gen+1}',champion.copy()))
            print('Search',d,gen+1,float(losses.min()),round(time.time()-clock,2),flush=True)
    del train
    valid=sequence(raw,d,'valid')
    with (work/f'valid{d}.csv').open('w',newline='')as f:
        log=csv.writer(f,lineterminator='\n')
        log.writerow(['candidate','scene','eligible','loss',*fields,*names])
        def evaluate(models,eligible):
            def check(pair):
                i,k=pair
                label,m=models[i]
                key,x=valid[k]
                s=scores(model(x[:2],m,300,layers),x)
                return [label,key,eligible,objective(s),*s,*m]
            rows=list(pool.map(check,[(i,k)for i in range(len(models))for k in range(len(valid))]))
            log.writerows(rows);f.flush()
            return [np.mean([float(r[3])for r in rows if r[0]==label])for label,_ in models]
        losses=evaluate(archive,1)
        choice=int(np.argmin(losses))
        name,w=archive[choice]
        print('Validation',d,name,losses,round(time.time()-clock,2),flush=True)
        zero=w.copy();zero[[5,12,20]]=0
        no_gain=w.copy();no_gain[24:]=0
        no_loop=w.copy();no_loop[20]=0
        controls=[('prior',prior),('no_history',zero),('no_gain',no_gain),('no_loop',no_loop)]
        print('Controls',d,evaluate(controls,0),round(time.time()-clock,2),flush=True)
    paths=hashes(work,d)
    lock=dict(dim=d,layers=layers,candidate=name,weights=w.astype('f').tolist(),hashes=paths,parameters=names)
    (work/f'fixed{d}.json').write_text(json.dumps(lock,indent=2)+'\n')

def hashes(work,d):
    return {p.name:sha256(p) for p in [
        here/'Relay.cpp',here/'Fit.py',here/'Engine.py',v10/'MPM'/'index.csv',
        v11/'Sand'/'Results'/f'fixed{d}.json',work/f'train{d}.csv',work/f'valid{d}.csv',work/'Relay.dll']}

if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=8)as pool:
        for d in (2,3):search(Path(sys.argv[1]),Path(sys.argv[2]),d,pool)
