"""Post-selection validation diagnostics. No writes to model artifacts."""
from Fit import *
from Score import check
def ablate(work,raw):
    fixed=check(work)
    model=Relay(work)
    rows=[]
    with ThreadPoolExecutor(max_workers=2) as workers:
        for d in (2,3):
            valid=sequence(raw,d,'valid')
            with (work/f'valid{d}.csv').open() as f:
                choice=json.loads((work/f'fixed{d}.json').read_text())['candidate']
                for r in csv.DictReader(f):
                    if r['candidate']==choice:
                        rows.append([d,r['scene'],'selected',r['position'],r['velocity']])
            def evaluate(pair):
                idx,index=pair
                scene,x=valid[idx]
                m=fixed[d].copy()
                m[index]=0
                result=scores(model(x,m,300),x)
                return [d,scene,'lag_zero' if index==3 else 'node_gain_zero',result[0],result[2]]
            rows.extend(workers.map(evaluate,[(i,j) for i in range(len(valid)) for j in (3,35)]))
    with (here/'Results'/'ablation.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['dim','scene','path','position','velocity'])
        w.writerows(rows)
    for d in (2,3):
        for arm in ('selected','lag_zero','node_gain_zero'):
            print(d,arm,np.mean(np.asarray([r[3:] for r in rows if r[0]==d and r[2]==arm],float),axis=0))
if __name__=='__main__':ablate(*map(Path,sys.argv[1:3]))
