"""Audit model selection and test results without fitting or changing the model."""
from Fit import *

def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def verify(root=HERE/'Results'):
    baseline=read(HERE.parents[1]/'16-EXAMM-13/Table5/Results/scenes.csv')
    official=read(HERE.parents[1]/'14-EXAMM-11/Authors/Results/appendix.csv')
    summary=[]
    for d,n in ((2,30),(3,100)):
        prior=root/'Initial'/f'D{d}'
        late=root/'Refine'/f'D{d}'
        initial=json.loads((prior/'Selected.json').read_text())
        ck=json.loads((late/'Selected.json').read_text())
        assert len(read(prior/'Search.csv'))==108 and len(read(late/'Search.csv'))==160
        options=read(late/'Candidates.csv')
        assert len(options)==20 and len(read(late/'Validation.csv'))==20*VALID[d]
        assert ck['validation_score']==min(float(r['score']) for r in options+[dict(score=initial['validation_score'])])
        assert ck['genome']==(json.loads(options[ck['generation']-1]['genome']) if ck['generation'] else initial['genome'])
        test=[r for r in read(root/'Refine/Test.csv') if int(r['dim'])==d]
        old=[r for r in baseline if r['model']=='EXAMM13' and int(r['dim'])==d]
        ref=[r for r in official if int(r['dim'])==d]
        assert len(test)==len(old)==len(ref)==n
        for i,(a,b,c) in enumerate(zip(test,old,ref),1):
            assert int(a['scene'])==int(b['scene'])==int(c['scene'])==i
            assert a['particles'].split('.')[0]==b['particles']==c['particles']
            assert int(a['generation'])==ck['generation']
            assert all(np.isfinite(float(a[k])) and float(a[k])>=0 for k in FIELDS)
            assert abs(float(a['future'])*300-float(a['rmse'])*301)<1e-7
        def column(rows,key):return np.array([float(r[key]) for r in rows])
        e=column(test,'rmse')
        t=column(ref,'appendix')
        p=column(old,'rmse_with_seed')
        idx=np.random.default_rng(14024+d).integers(0,n,(20000,n))
        low,high=np.quantile(100*(1-e[idx].mean(1)/t[idx].mean(1)),[.025,.975])
        r=dict(dim=d,scenes=n,gen=ck['generation'],rmse14=e.mean(),rmse13=p.mean(),trace=t.mean(),
               gain13=100*(1-e.mean()/p.mean()),gain_trace=100*(1-e.mean()/t.mean()),
               ci_low=low,ci_high=high,wins_trace=int((e<t).sum()),
               outside=int(column(test,'outside').sum()),overlap_pct=column(test,'overlap').mean()*100,
               energy_pct=column(test,'energy_error').mean()*100,wall_ms=column(test,'wall_ms').mean(),
               gpu_ms=column(test,'gpu_ms').mean(),final=column(test,'final').mean())
        summary.append(r)
        print(' '.join('%s=%.5g'%(k,v) for k,v in r.items()))
    with (root/'Summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(summary)
if __name__=='__main__':
    import sys
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'Results')
