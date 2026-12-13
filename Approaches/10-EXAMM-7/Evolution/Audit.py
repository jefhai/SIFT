"""Blind test of frozen direct-pair resolvers, swapping radii and packing state."""
from Samples import *
import argparse, json, subprocess, tempfile, shutil

def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def compare(dest,cases):
    old=read_csv(DATA.parent/'Evolution/Results/cases.csv')
    current={r['folder']:r for r in cases if r['model']=='FP16-state'}
    archived={r['folder']:r for r in old if r['model']=='Deployed-FP16-state'}
    assert set(current)==set(archived)
    families={f.split('-')[1] for f in current}
    rows=[]
    for fam in ['all']+sorted(families):
        keys=[f for f in current if fam=='all' or f.split('-')[1]==fam]
        weights=[current[k]['rows'] for k in keys]
        assert weights==[int(archived[k]['rows']) for k in keys]
        mean=lambda source: np.average([float(source[k]['vector_nNs']) for k in keys],weights=weights)
        a,b=mean(archived),mean(current)
        rows.append(dict(family=fam,rows=sum(weights),cases=len(keys),examm5_nNs=a,examm7_nNs=b,
                         improvement_pct=100*(1-b/a),better=sum(current[k]['vector_nNs']<float(archived[k]['vector_nNs']) for k in keys)))
    save(dest/'comparison.csv',rows)

def audit(exe,compiler,dest,winners):
    dest.mkdir(parents=True,exist_ok=False)
    chosen=json.loads((winners/'winner.json').read_text())
    assert digest(winners/'Pair.hlsl')==chosen['shader']
    coeff=chosen['friction']['coefficients']
    probes=load('test',coeff)
    x=np.concatenate([t[5] for t in probes])
    f=np.array([row[0] for row in probes for _ in row[3]])
    fam=np.array([s.split('-')[1] for s in f])
    impacts=np.isin(fam,['NormalImpact','SpinningImpact','FastSpin'])
    dt,ra,rb,m,d,u,s,kn,kt,zn,zt,mu,jn,jt,js,xi1,xi2=x.T
    speed=np.maximum(1.e-8,np.hypot(u,np.maximum(0,d)/dt))
    fr=np.clip(np.polyval(coeff,mu),.01,1.)
    cap=np.maximum(0.,u+np.hypot(u,np.maximum(0,d)*np.sqrt(kn/m)))
    scales=np.stack([2*speed,s*(2./3.5)],1)
    target=np.concatenate([t[4] for t in probes])*scales
    table=[];cases=[]
    def record(name,arr):
        n,t=arr.T
        assert np.isfinite(arr).all() and (arr>=0).all()
        err=np.hypot(m*n-jn,np.hypot(m*t+jt,js))
        budget=kn*np.maximum(0,d)**2*.5
        work=m*(.5*(n*n+3.5*t*t)-u*n-s*t)
        available=budget+.5*m*(u*u+s*s/3.5)
        tolerance=(2.e-6 if name=='FP16-state' else 1.e-12)*available+1.e-18
        assert (work<=budget+tolerance).all(),(name,np.max(work-budget))
        pred=np.hypot(n-target[:,0],t-target[:,1])
        def metrics(ids):
            return dict(model=name,rows=int(ids.sum()),normal_nNs=1e9*np.abs(m*n-jn)[ids].mean(),
                        tangent_nNs=1e9*np.hypot(m*t+jt,js)[ids].mean(),
                        vector_nNs=1e9*err[ids].mean(),target_error_mps=pred[ids].mean(),
                        max_excess_J=max(0.,(work-budget)[ids].max()),missed=int(((n==0)&(jn>0)&ids).sum()))
        for label,ids in [('all',np.ones(len(n),bool)),('impacts',impacts),('other',~impacts)]:
            table.append(dict(group=label,**metrics(ids)))
        for folder in sorted(set(f)):
            cases.append(dict(folder=folder,**metrics(f==folder)))
    # Fixed analytical control with the same anti-slip direction and energy cap.
    baseline=np.minimum(cap,np.maximum(0.,1.25*u+np.minimum(.08,.2*np.maximum(0,d)/dt)))
    record('Analytical',np.stack([baseline,np.minimum(mu*baseline,s/3.5)],1))
    record('Projected-label',target)
    def decode(raw):
        assert np.max(abs(raw))<1.00001
        n,t=(np.maximum(0,raw)*scales).T
        n=np.minimum(n,cap)
        return np.stack([n,np.minimum(t,n*fr)],1)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        tmp=Path(tmp)
        shutil.copyfile(winners/'friction.txt',tmp/'friction.txt')
        write_dataset(tmp/'test.txt',probes)
        for seed in SEEDS:
            name=f'Direct-{seed}'
            folder=winners/name
            model=json.loads((folder/'winner.json').read_text())
            assert model['sha256']==digest(folder/'winner.bin')
            assert model['data_manifest']==digest(DATA/'manifest.csv')
            def replay(path):
                subprocess.run([exe,'--audit',folder/'winner.bin',path,'out.csv','Pair.hlsl'],check=True,cwd=tmp)
                assert model['shader']==digest(tmp/'Pair.hlsl')==digest(folder/'Pair.hlsl')
                return decode(np.loadtxt(tmp/'out.csv',delimiter=',',skiprows=1))
            pred=replay('test.txt')
            record(name,pred)
            if seed==chosen['seed']:
                reference=pred
                rows=(tmp/'test.txt').read_text().splitlines()
                (tmp/'cold.txt').write_text(''.join('0 '+r.split(' ',1)[1]+'\n' for r in rows))
                record('Cold-start',replay('cold.txt'))
        with (tmp/'raw.txt').open('w') as fp:
            for *_,raw in probes:
                np.savetxt(fp,np.column_stack([np.arange(len(raw)),raw]),fmt=['%d']+['%.17g']*17)
        subprocess.run([compiler,ROOT/'Evolution/Replay.cpp','-I'+str(winners),'-std=c++20','-static','-O2',
                        '-o','Replay.exe'],check=True,cwd=tmp)
        subprocess.run([tmp/'Replay.exe','raw.txt','probe.txt'],check=True,cwd=tmp)
        cpu=np.loadtxt(tmp/'probe.txt')
        full=np.absolute(cpu[:,:2]-reference).max()
        packed=np.absolute(cpu[:,3:]-reference).max()
        assert full<1e-5 and np.abs(cpu[:,2]-fr).max()<1.e-6 and packed<1.e-3
        assert (cpu[:,4]<=cpu[:,2]*cpu[:,3]+1.e-6).all()
        record('FP16-state',cpu[:,3:])
    good=(s>.015)&(jn/m>1.e-4)&(s>2*jn/m)
    response=np.hypot(jt[good],js[good])/jn[good]
    save(dest/'checks.csv',[dict(episodes=len(probes),rows=len(x),float_max_mps=full,half_max_mps=packed,
            swapped_exact=True,slides=int(good.sum()),friction_mae=np.abs(fr[good]-response).mean(),
            friction_rmse=np.sqrt(np.mean((fr[good]-response)**2)),
            nominal_mu_rmse=np.sqrt(np.mean((mu[good]-response)**2)),
            nominal_mu_mae=np.abs(mu[good]-response).mean())])
    save(dest/'heldout.csv',table)
    save(dest/'cases.csv',cases)
    compare(dest,cases)
    save(dest/'inputs.csv',[dict(folder=r['folder'],split=r['split'],sha256=digest(DATA/r['folder']/'impulses.csv'))
                            for r in read_csv(DATA/'manifest.csv')])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('exe',type=Path)
    p.add_argument('compiler')
    p.add_argument('output',type=Path)
    p.add_argument('winners',type=Path,nargs='?',default=ROOT/'Evolution/Winners')
    args=p.parse_args()
    audit(args.exe.resolve(),args.compiler,args.output.resolve(),args.winners.resolve())
