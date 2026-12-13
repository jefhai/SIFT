"""Validate the ten-arm replay, aggregate raw measurements and render a GitHub SVG."""
import csv,sys,statistics as stats,math,shutil
from pathlib import Path
from html import escape
base=Path(__file__).resolve().parent
names=['Grain','TRACE','EXAMM']+['EXAMM'+str(i) for i in range(2,9)]
def read(path):
    with path.open(encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def write(name,rows):
    with (base/name).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

if len(sys.argv)==2:
    root=Path(sys.argv[1])
    records=[]
    for model in names:
        for rep in ('1','2','3'):
            for obs in read(root/f'{model}-{rep}.csv'):
                records.append(dict(model=model,repeat=rep,**obs))
    write('quality.csv',records)
    for name in ['frames.csv','summary.csv']:shutil.copyfile(root/name,base/name)
runs=read(base/'summary.csv')
frames=read(base/'frames.csv')
obs=read(base/'quality.csv')
assert len(runs)==30 and len(frames)==5520 and len(obs)==130
def query(data,name,r):
    return [v for v in data if v['model']==name and int(v['repeat'])==r]
series=[]
for n in names:
    for r in (1,2,3):
        run,=query(runs,n,r)
        assert int(run['grains'])==1850398 and abs(float(run['mass_kg'])-8.357806876919)<1.e-9
        assert names[(int(run['slot'])-1+3*(r-1))%10]==n
        data=query(frames,n,r)
        assert [int(x['frame']) for x in data]==list(range(1,185))
        ms=[float(x['gpu_ms']) for x in data]
        assert min(ms)>0 and abs(stats.mean(ms)-float(run['mean_gpu_ms']))<1e-8
        p95=sorted(ms)[174]
        assert abs(p95-float(run['p95_gpu_ms']))<1e-8
        s={x['snapshot']:x for x in query(obs,n,r)}
        assert set(s)==(set('F001 F017 F042 F074 F101 F124 F184'.split()) if r==1 else {'F074','F101','F184'})
        assert all(x['grains']=='1850398' and abs(float(x['mass_kg'])-8.357806876919)<1e-9 for x in s.values())
        series.append(dict(model=n,repeat=r,mean_ms=stats.mean(ms),p95_ms=p95,
            dig_pairs=int(s['F074']['over_50pct']),lift=int(s['F101']['above75']),
            after_pairs=int(s['F184']['over_50pct']),intrusions=int(s['F184']['leaks'])))
write('runs.csv',series)
rows=[dict(model=n,**{k:stats.mean(x[k] for x in series if x['model']==n)
    for k in list(series[0])[2:]}) for n in names]
write('means.csv',rows)
ink='#133439'
muted='#48656A'
teal='#0B7369'
coral='#BD4A27'
elements=['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="818" viewBox="0 0 1280 818" font-family="Arial, sans-serif" role="img" aria-labelledby="title desc">',
    '<title id="title">One scoop stroke across ten GPU solvers</title>',
    '<desc id="desc">Mean solver time, elevated grains, and counts of severely overlapping pairs during the dig and after tipping. See the linked data table for exact values.</desc>']
def rect(x,y,w,h,col,r=0):
    elements.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" rx="{r}" fill="{col}"/>')
def text(x,y,msg,size=21,col=ink,bold=False,end=False):
    elements.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{col}" font-weight="{700 if bold else 400}" text-anchor="{"end" if end else "start"}">{escape(msg)}</text>')
rect(0,0,1280,818,'#F6F9F7',20)
text(36,54,'One scoop stroke, ten solvers',36,ink,True)
text(1243,51,'RTX 5070 Ti   /   D3D11',21,muted,True,True)
text(36,92,'1,850,398 grains    ·    12 slats    ·    184 frames    ·    mean of three runs per scene',23,muted)
rect(35,116,1210,2,'#CADBD7')
text(36,159,'Scene',23,ink,True)
text(237,159,'GPU time',23,ink,True)
text(237,188,'ms per frame',19,muted)
text(577,159,'Lifted grains',23,ink,True)
text(577,188,'above 75 mm at lift',19,muted)
text(902,159,'Severely overlapping pairs',23,ink,True)
text(1040,188,'at dig',19,muted,False,True)
text(1236,188,'after tip',19,muted,False,True)
for i,row in enumerate(rows):
    y=224+i*51
    name=['Grain GPU','TRACE','EXAMM'][i] if i<3 else f'EXAMM - {i-1}'
    col=['#305D98','#835493'][i] if i<2 else coral if i==9 else teal
    if i in (0,1):rect(24,y-25,1232,49,'#EAF0F5',6)
    elif i==9:rect(24,y-25,1232,49,'#FCE8DD',6)
    elif i%2==0:rect(24,y-25,1232,49,'#EDF3F0',6)
    text(37,y+8,name,22,col,True)
    for x,w,k,num in [(237,210,'mean_ms',f"{row['mean_ms']:.2f}"),(577,177,'lift',f"{row['lift']:,.0f}")]:
        rect(x,y-8,w,16,'#D9E5E2',4)
        rect(x,y-8,w*row[k]/max(a[k] for a in rows),16,col,4)
        text(x+w+85,y+8,num,22,ink,True,True)
    for x,k in [(1040,'dig_pairs'),(1236,'after_pairs')]:
        v=row[k]
        text(x,y+8,('<1' if 0<v<1 else f'{v:,.0f}'),23,ink,False,True)
rect(35,724,1210,2,'#CADBD7')
text(36,759,'Lower times and fewer severe overlaps are better. Lift includes airborne grains and has no measured target.',20,muted)
text(36,791,'Severe overlap exceeds half the sum of the radii. TRACE uses the local compact model. Rendering is excluded.',20,muted)
(base/'Comparison.svg').write_text('\n'.join(elements+['</svg>','']),encoding='utf-8')
print('Validated 30 runs, 5,520 frames and 130 full-bed snapshots.')
