"""Pair the fixed model test scores by public trajectory ID."""
from pathlib import Path
import csv,json,sys,os
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
import numpy as np
here=Path(__file__).resolve().parent
old=here.parents[1]/'13-EXAMM-10'/'Paper'/'Results'/'Hybrid'
out=here/'Results'

def read(path):
    with path.open() as f:return list(csv.DictReader(f))

def write(path,keys,rows):
    with path.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(keys.split())
        w.writerows(rows)

def compare(work):
    rng=np.random.default_rng(82051)
    baseline=read(work/'baseline.csv')
    assert len(baseline)==130
    rows=[]
    for d,n in ((2,30),(3,100)):
        ref=old/f'Frozen-{d}'
        v=[r for r in baseline if int(r['dim'])==d]
        a=read(ref/'trajectories.csv')
        b=read(out/f'trajectories{d}.csv')
        assert len(v)==len(a)==len(b)==n
        if d==2:
            short=read(old/'Frozen-2-short'/'trajectories.csv')
            for x,y in zip(a,short):
                assert x['trajectory']==y['trajectory']
                x['short_avg']=y['short_avg']
        for j,(u,x,y) in enumerate(zip(v,a,b),1):
            assert int(u['trajectory'])==int(x['trajectory'])==int(y['trajectory'])==j
            assert int(x['particles'])==int(y['particles'])
            x['velocity_rmse']=u['mean_velocity_rmse']
            x['last_velocity_rmse']=u['final_velocity_rmse']
            x['static_ids']=x['prediction_final_static_ids']
            x['outside_ids']=x['prediction_ever_outside']
        meta=json.loads((ref/'summary.json').read_text())
        assert meta['test_sha256']==json.loads((out/'test-hashes.json').read_text())[str(d)]
        sample=rng.integers(n,size=(10000,n))
        keys=['roll_avg','roll_future','final','velocity_rmse','last_velocity_rmse','ke_mae','static_ids','outside_ids']
        if d==2:keys+=['short_avg','deposit']
        for key in keys:
            x=np.array([float(r[key]) for r in a])
            y=np.array([float(r[key]) for r in b])
            if key in ('static_ids','outside_ids'):
                rows.append([d,key,n,x.sum(),y.sum(),int((y<x).sum()),'','',''])
            else:
                pct=100*(1-y.mean()/x.mean())
                ci=np.percentile(100*(1-y[sample].mean(1)/x[sample].mean(1)),[2.5,97.5])
                rows.append([d,key,n,x.mean(),y.mean(),int((y<x).sum()),pct,*ci])
        for key in ('roll_avg','velocity_rmse','final'):
            print([row for row in rows if row[0]==d and row[1]==key][0])
    write(out/'paired.csv','dim metric trajectories hybrid10 relay11 lower_count reduction_pct low95_pct high95_pct',rows)
    write(out/'hybrid-velocity.csv','dim trajectory mean_velocity_rmse final_velocity_rmse',[list(r.values()) for r in baseline])

def chart():
    xml=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 452" width="1040" height="452" role="img" aria-labelledby="title desc">',
         '<title id="title">Mean particle position error over 300 predicted steps</title>',
         '<desc id="desc">Paired trajectories on Sand and Sand-3D. The table reports exact averages and paired uncertainty.</desc>',
         '<rect width="1040" height="452" fill="#fff"/>',
         '<g font-family="Arial,Helvetica,sans-serif" fill="#123044">']
    def text(x,y,s,size=17,b=False,anchor="start"):
        xml.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if b else 400}" text-anchor="{anchor}">{s}</text>')
    text(30,42,'Position error over 300 predicted steps',29,True)
    text(30,75,'Mean scene RMSE in metres',19)
    colors=['#bc510f','#007565']
    for k,name in enumerate(['EXAMM - 10 Hybrid','EXAMM - 11 Relay']):
        x=546+k*243
        xml.append(f'<path d="M{x},68h35" stroke="{colors[k]}" stroke-width="4"/>')
        text(x+45,74,name,17,True)
    for d in (2,3):
        sets=[read(old/f'Frozen-{d}'/'curves.csv'),read(out/f'curves{d}.csv')]
        x=70+(d-2)*506
        text(x,123,'Sand · 30 scenes' if d==2 else 'Sand-3D · 100 scenes',20,True)
        for i in range(5):
            y=374-56*i
            text(x-11,y+6,f'{.1*i:.1f}',16,False,'end')
            xml.append(f'<path d="M{x},{y}h417" stroke="#d2e1e6"/>')
            text(x+417*i/4,401,int(i*75),16,False,'middle')
        text(x+208.5,432,'Step',17,True,'middle')
        for index,table in enumerate(sets):
            key=['rmse_mean','position_rmse_m'][index]
            pts=[f'{x},374']
            for r in table:
                z=float(r[key])
                assert 0<=z<=.4
                pts.append(f'{x+float(r["step"])*417/300:.2f},{374-z*560:.2f}')
            xml.append(f'<polyline fill="none" stroke="{colors[index]}" stroke-width="3.4" stroke-linejoin="round" points="{" ".join(pts)}"/>')
    xml.append('</g></svg>')
    (out/'Rollout.svg').write_text('\n'.join(xml)+'\n',encoding='utf-8')
if __name__=='__main__':
    compare(Path(sys.argv[1]))
    chart()
