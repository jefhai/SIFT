"""Evaluate frozen seeds and controls. Test records are opened here only."""
from Dataset import *
import sys,os,json,re,subprocess,tempfile

def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def decoder_floor(samples):
    # Oracle projection onto the attainable impulses. Independent gain bounds
    # and Coulomb clipping make the closest feasible tangent piecewise linear
    # in normal impulse. Check breakpoints and the stationary point on each
    # type of segment (constant tangent or tangent = mu * normal).
    dt,gap,u,s,m,mu,jn,jt=np.concatenate([r[5] for r in samples]).T
    d=np.maximum(-gap,0.)
    base=m*np.maximum(0.,1.035*u+.10*d/dt)
    cap=m*np.maximum(0.,u+np.sqrt(u*u+220*d*d/m))
    lo,hi=np.minimum(.65*base,cap),np.minimum(1.35*base,cap)
    tlo,thi=.5*m*s/3.5,1.5*m*s/3.5
    candidates=np.stack([lo,hi,jn,(jn+mu*jt)/(1.+mu*mu),jt/mu,tlo/mu,thi/mu])
    n=np.clip(candidates,lo,hi)
    t=np.clip(jt,np.minimum(tlo,n*mu),np.minimum(thi,n*mu))
    error=np.hypot(n-jn,t-jt).min(0)
    fixed=(hi==0)&(jn>0)
    false_push=(lo>0)&(jn==0)
    return dict(rows=len(jn),active=int((jn>0).sum()),zero_base_misses=int(fixed.sum()),
                miss_error_nNs=1e9*error[fixed].sum()/len(jn),
                forced_false=int(false_push.sum()),
                false_error_nNs=1e9*error[false_push].sum()/len(jn),
                above_cap=int((jn>cap+1e-15).sum()),
                cap_normal_nNs=1e9*np.maximum(0.,jn-cap).mean(),
                floor_nNs=1e9*error.mean(),outside=int((error>1e-15).sum()))

def compare(dest, cases, local, selected):
    # Determine novelty from the actual split. Correlated rows in a trajectory
    # stay together throughout the paired bootstrap.
    shapes={c['family'] for c in cases if c['split']!='test'}
    moves={c['motion'] for c in cases if c['split']!='test'}
    groups={'all':[],'unseen_shape':[],'unseen_motion':[],'unseen_both':[]}
    for c in cases:
        if c['split']!='test': continue
        shape,move=c['family'] not in shapes,c['motion'] not in moves
        groups['all'].append(c['folder'])
        if shape: groups['unseen_shape'].append(c['folder'])
        if move: groups['unseen_motion'].append(c['folder'])
        if shape and move: groups['unseen_both'].append(c['folder'])
    index={(r['model'],r['folder']):r for r in local}
    results=[]
    rng=np.random.default_rng(51)
    for group,folders in groups.items():
        if not folders:continue
        n=np.array([index['Analytical',f]['rows'] for f in folders])
        resample=rng.integers(0,len(n),size=(10000,len(n)))
        def err(model):
            return np.array([index[model,f]['combined_nNs'] for f in folders])
        paired=[(selected['Aware'],x) for x in ('Analytical',selected['Blind'],'Aware-post-mask','Aware-no-memory')]
        paired.extend((f'Aware-{s}',f'Blind-{s}') for s in SEEDS)
        for a,b in paired:
            x,y=err(a),err(b)
            xx,yy=n*x,n*y
            bx,by=xx[resample].sum(1),yy[resample].sum(1)
            limits=np.quantile(100*(1-bx[by>0]/by[by>0]),[.025,.975])
            results.append(dict(group=group,model=a,control=b,rows=n.sum(),cases=len(n),
                better=int((x<y).sum()),tied=int((x==y).sum()),worse=int((x>y).sum()),
                combined_nNs=xx.sum()/n.sum(),control_nNs=yy.sum()/n.sum(),
                improvement_pct=100*(1-xx.sum()/yy.sum()),lower_pct=limits[0],upper_pct=limits[1]))
    save(dest/'paired.csv',results)

def audit(exe,compiler,dest,winners):
    dest.mkdir(parents=True,exist_ok=False)
    selected={}
    for arm in ARMS:
        info=json.loads((winners/(arm+'.json')).read_text())
        selected[arm]=arm+'-'+str(info['seed'])
        assert digest(winners/('Genome.hlsl' if arm=='Aware' else 'Blind.hlsl'))==info['shader']
        assert info['data_manifest']==digest(DATA/'manifest.csv')
    samples=load('test')
    cases=read_csv(DATA/'manifest.csv')
    families={c['folder']:c['family'] for c in cases if c['split']=='test'}
    save(dest/'inputs.csv',[dict(folder=c['folder'],split=c['split'],
         contacts_sha256=digest(DATA/c['folder']/'contacts.csv')) for c in cases])
    save(dest/'limits.csv',[dict(folder='all',**decoder_floor(samples))]+[
        dict(folder=f,**decoder_floor([s for s in samples if s[0]==f])) for f in families])
    keys=np.array([f for f,_,_,x,*_ in samples for _ in x])
    results=[];local=[];parity=[]
    def record(name,arr):
        results.append(dict(model=name,**metrics(samples,arr)))
        for f in sorted(set(keys)):
            local.append(dict(model=name,folder=f,family=families[f],
                              **metrics([r for r in samples if r[0]==f],arr[keys==f])))
    record('Analytical',np.zeros((len(keys),2)))
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        work=Path(tmp)
        with (work/'raw.txt').open('w') as f:
            for *_,obs in samples:
                np.savetxt(f,np.column_stack([np.arange(len(obs)),obs]),fmt=['%d']+['%.17g']*14)
        for arm in ARMS:
            write_dataset(work/'test.txt',samples,arm=='Blind')
            env={**os.environ}
            env.pop('SIFT_WALL_BLIND',None);env.pop('SIFT_WALL_METER',None)
            if arm=='Blind':env['SIFT_WALL_BLIND']='1'
            for seed in SEEDS:
                name=f'{arm}-{seed}'
                folder=winners/name
                info=json.loads((folder/'winner.json').read_text())
                assert digest(folder/'winner.bin')==info['sha256']
                subprocess.run([exe,'--audit',folder/'winner.bin','test.txt','out.csv','audit.hlsl'],
                               check=True,cwd=work,env=env)
                assert digest(work/'audit.hlsl')==info['shader']==digest(folder/'Genome.hlsl')
                raw=np.loadtxt(work/'out.csv',delimiter=',',skiprows=1)
                record(name,raw)
                if name!=selected[arm]:
                    continue
                code=(folder/'Genome.hlsl').read_text().replace('inout float2 hidden','float2& hidden')
                code=re.sub(r'(?<![\w.])(\d+\.\d*|\.\d+)([eE][-+]?\d+)?(?![\w.])',r'\1\2f',code)
                (work/'Replay.inc').write_text(code)
                subprocess.run([compiler,'-I.',HERE/'Replay.cpp','-std=c++20','-O2','-static','-o','Replay.exe'],check=True,cwd=work)
                subprocess.run([work/'Replay.exe','raw.txt','cpu.txt'],check=True,cwd=work)
                cpu=np.loadtxt(work/'cpu.txt')
                reference=1+raw*[.35,.50]
                check=dict(winner=name,steps=len(keys),float_max_abs_gain=float(np.abs(cpu[:,:2]-reference).max()),
                           packed_max_abs_gain=float(np.abs(cpu[:,2:]-reference).max()))
                assert check['float_max_abs_gain']<.0001
                parity.append(check)
                record(arm+'-FP16-state',(cpu[:,2:]-1)/[.35,.50])
                if arm=='Aware':
                    # Same genome and history mechanism, withdraw direct geometry
                    # from the network only. Keep the analytic decoder unchanged.
                    write_dataset(work/'mask.txt',samples,True)
                    subprocess.run([exe,'--audit',folder/'winner.bin','mask.txt','mask.csv','mask.hlsl'],
                                   check=True,cwd=work,env=env)
                    assert digest(work/'mask.hlsl')==info['shader']
                    record('Aware-post-mask',np.loadtxt(work/'mask.csv',delimiter=',',skiprows=1))
                    # Reuse the same weights, but force a cold start each row.
                    rows=(work/'test.txt').read_text().splitlines()
                    (work/'cold.txt').write_text(''.join('0 '+row.split(' ',1)[1]+'\n' for row in rows))
                    subprocess.run([exe,'--audit',folder/'winner.bin','cold.txt','cold.csv','cold.hlsl'],
                                   check=True,cwd=work,env=env)
                    assert digest(work/'cold.hlsl')==info['shader']
                    record('Aware-no-memory',np.loadtxt(work/'cold.csv',delimiter=',',skiprows=1))
    for item in results:
        print(item['model'],item['rows'],item['normal_nNs'],item['tangent_nNs'],item['combined_nNs'])
    save(dest/'parity.csv',parity)
    save(dest/'heldout.csv',results)
    save(dest/'cases.csv',local)
    compare(dest,cases,local,selected)

if __name__=='__main__':
    audit(Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]).resolve(),
          Path(sys.argv[4]).resolve() if len(sys.argv)>4 else HERE/'Winners')
