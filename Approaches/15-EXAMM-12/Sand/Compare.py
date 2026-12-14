"""Pair each frozen trajectory with earlier archives of the same public split."""
from Engine import *
from Refine import rows
out=here/'Results'
previous=v11/'Sand'/'Results'
authors=v11/'Authors'/'Results'

def write(path,fields,data):
    with path.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(fields.split())
        w.writerows(data)

def compare():
    rng=np.random.default_rng(120312)
    appendix=rows(authors/'appendix.csv')
    checkpoint=rows(authors/'checkpoint.csv')
    assert json.loads((out/'test-hashes.json').read_text())==json.loads((previous/'test-hashes.json').read_text())
    result=[]
    phases=[]
    for d,n in ((2,30),(3,100)):
        current=rows(out/f'trajectories{d}.csv')
        old=rows(previous/f'trajectories{d}.csv')
        print('Sanity',d,'outside IDs, static IDs, median peak ratio',
              sum(int(r['outside_ids'])for r in current),
              sum(int(r['static_ids'])for r in current),
              np.median([float(r['ke_peak_ratio'])for r in current]))
        assert len(current)==len(old)==n
        printed=[r for r in appendix if int(r['dim'])==d]
        direct=[r for r in checkpoint if int(r['dim'])==d]
        assert len(printed)==n
        for i,(a,b,c)in enumerate(zip(current,old,printed),1):
            assert i==int(a['trajectory'])==int(b['trajectory'])==int(c['scene'])
            assert a['particles']==b['particles']==c['particles']
        for a in direct:
            i=int(a['scene'])-1
            assert a['grains']==current[i]['particles'] and abs(float(a['relay'])-float(old[i]['roll_avg']))<1e-6

        def matched(source,reference,fieldmap):
            ids=[int(r['trajectory']if 'trajectory'in r else r['scene'])-1 for r in reference]
            assert len(set(ids))==len(reference)
            k=len(reference)
            draws=rng.integers(k,size=(10000,k))
            for metric,key in fieldmap.items():
                x=np.asarray([float(r[key]) for r in reference])
                y=np.asarray([float(current[j][metric])for j in ids])
                pct=100*(1-y.mean()/x.mean())
                low,high=np.percentile(100*(1-y[draws].mean(1)/x[draws].mean(1)),[2.5,97.5]) if k>1 else ('','')
                result.append([d,source,metric,k,x.mean(),y.mean(),int((y<x).sum()),int((y<=.7*x).sum()),pct,low,high])
                print(result[-1])
        keys='roll_avg roll_future final velocity_rmse last_velocity_rmse ke_mae'.split()
        if d==2:keys+=['short_avg','deposit']
        matched('Relay11',old,{k:k for k in keys})
        matched('TRACE_appendix',printed,{'roll_avg':'appendix','final':'appendix_final'})
        matched('TRACE_checkpoint',direct,{'roll_avg':'trace','roll_future':'trace_future','final':'trace_final','velocity_rmse':'trace_velocity'})
        def period(label,curve,pos,vel):
            assert len(curve)==300
            for a,b in ((1,20),(21,80),(81,160),(161,240),(241,300)):
                p=np.mean([float(r[pos])for r in curve[a-1:b]])
                v=np.mean([float(r[vel])for r in curve[a-1:b]])
                phases.append([d,label,n,a,b,p,v])
        for label,path in [('Relay11',previous),('Relay12',out)]:
            period(label,rows(path/f'curves{d}.csv'),'position_rmse_m','velocity_rmse_m_s')
        if n==len(direct):
            curve=[r for r in rows(authors/'curves.csv')if int(r['dim'])==d and int(r['step'])]
            assert all(int(r['observations'])==n for r in curve)
            period('TRACE_checkpoint',curve,'position','speed')
    write(out/'paired.csv','dim baseline metric count reference tensor12 lower lower30 reduction_pct low95_pct high95_pct',result)
    write(out/'phases.csv','dim model n first last position_rmse_m velocity_rmse_m_s',phases)

def chart():
    xml=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 722" width="1060" height="722" role="img" aria-labelledby="t d">',
         '<title id="t">Position and velocity errors over 300 predicted steps</title>',
         '<desc id="d">EXAMM - 11 and 12 on Sand and Sand-3D. The TRACE checkpoint has complete curves only for the 30 two-dimensional cases.</desc>',
         '<rect width="1060" height="722" fill="#fff"/>',
         '<g font-family="Arial,Helvetica,sans-serif" fill="#123044">']
    def text(x,y,s,size=17,b=False,anchor="start"):
        xml.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if b else 400}" text-anchor="{anchor}">{s}</text>')
    def line(x,y,w,color,stroke=1):
        xml.append(f'<path d="M{x},{y}h{w}" stroke="{color}" stroke-width="{stroke}"/>')
    text(38,45,'Prediction error over 300 steps',30,True)
    colors=['#bd5811','#394f93','#007565']
    for k,name in enumerate(['EXAMM - 11','TRACE checkpoint','EXAMM - 12']):
        x=[39,240,488][k]
        line(x,83,34,colors[k],4)
        text(x+44,89,name,19,True)
    text(1020,89,'Lower is better',18,False,'end')
    for d in (2,3):
        sets=[rows(previous/f'curves{d}.csv'),
              [r for r in rows(authors/'curves.csv') if int(r['dim'])==d and int(r['step'])] if d==2 else [],
              rows(out/f'curves{d}.csv')]
        x=80+(d-2)*505
        text(x,149,'Sand · 30 scenes' if d==2 else 'Sand-3D · 100 scenes',22,True)
        for row in (0,1):
            bottom=367+246*row
            text(x,bottom-181,'Position RMSE (mm)' if row==0 else 'Velocity RMSE (m/s)',18,True)
            scale=1000 if row==0 else 1
            label=['position_rmse_m','velocity_rmse_m_s'][row]
            other=['position','speed'][row]
            axis=240 if row==0 else 2
            for i in range(5):
                y=bottom-i*39
                text(x-12,y+5,f'{axis*i/4:g}',16,False,'end')
                line(x,y,420,'#d1dde3')
            for k,table in enumerate(sets):
                if not table:continue
                assert len(table)==300
                pts=[f'{x},{bottom}']if row==0 else []
                for r in table:
                    value=float(r[other if k==1 else label])*scale
                    assert value<=axis,(row,k,value)
                    pts.append(f'{x+int(r["step"])*1.4:.2f},{bottom-value/axis*156:.2f}')
                xml.append(f'<polyline fill="none" stroke="{colors[k]}" stroke-width="3.0" stroke-linejoin="round" points="{" ".join(pts)}"/>')
            for i in range(5):text(x+105*i,bottom+24,75*i,16,False,'middle')
        text(x+210,663,'Predicted step',17,True,'middle')
    text(38,704,'The archived TRACE checkpoint covers one 3D scene. The full 3D paper comparison uses the appendix.',17)
    xml.append('</g></svg>')
    (out/'Rollout.svg').write_text('\n'.join(xml)+'\n',encoding='utf-8')
if __name__=='__main__':
    compare()
    chart()
