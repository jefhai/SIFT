"""Check identity of every Sand trajectory across arms and produce paired scene-level intervals."""
from pathlib import Path
import csv,json,sys
import numpy as np
src=Path(__file__).resolve().parent
root=Path(sys.argv[1]) if len(sys.argv)>1 else src/'Results'
arms=['DEM','MPM','Hybrid']
ref=src.parents[1]/'12-EXAMM-9'/'Paper'/'Results'
def load(folder,task):
    path=folder/('Frozen-'+task)
    meta=json.loads((path/'summary.json').read_text())
    with (path/'trajectories.csv').open() as f:
        rows=list(csv.DictReader(f))
    assert meta['full_split'] and len(rows)==(30 if task.startswith('2') else 100)
    return meta,{k:np.array([float(r[k]) for r in rows]) for k in rows[0]}
with (root/'summary.csv').open('w',newline='') as stream,(root/'paired.csv').open('w',newline='') as out:
    stats=csv.writer(stream);paired=csv.writer(out)
    stats.writerow('task model metric statistic score trajectories'.split())
    paired.writerow('task metric model comparator improved_count change low95 high95'.split())
    rng=np.random.default_rng(10035)
    for t in ['2','2-short','3']:
        early,old=load(ref,t)
        vals={'EXAMM9':old}
        for arm in arms:
            meta,x=load(root/arm,t)
            provenance=json.loads((root/arm/'Provenance.json').read_text())
            assert meta['test_sha256']==early['test_sha256'] and meta['protocol']==early['protocol']
            assert meta['exe_sha256']==provenance['exe_sha256'] and provenance['arm']==arm
            assert meta['dt_seconds']==provenance['dt']==.0025
            for key in ('trajectory','particles',*[k for k in x if k.startswith('reference_')]):
                assert np.array_equal(x[key],old[key])
            vals[arm]=x
        n=len(old['particles'])
        ids=rng.integers(0,n,(10000,n))
        keys=['short_avg'] if t=='2-short' else ['roll_avg','roll_future','final','ke_peak_ratio','ke_mae','prediction_ever_outside','prediction_final_static_ids']
        if t=='2':keys.append('deposit')
        for k in keys:
            fn='median' if k=='ke_peak_ratio' else 'sum' if k.startswith('prediction') else 'mean'
            for name,x in vals.items():
                total=getattr(np,fn)(x[k])
                stats.writerow([t,name,k,fn,total,n])
                if k in ['roll_avg','ke_peak_ratio','short_avg']:print(t,name,k,round(total,6))
            if fn!='mean':continue
            for name,control in [('Hybrid','DEM'),('Hybrid','MPM'),('MPM','DEM')]+[(a,'EXAMM9') for a in arms]:
                delta=vals[name][k]-vals[control][k]
                ci=np.percentile(delta[ids].mean(1),[2.5,97.5])
                paired.writerow([t,k,name,control,int((delta<0).sum()),delta.mean(),*ci])
