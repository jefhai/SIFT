"""Compare the last 150 ms of transport through +400 ms, in scoop coordinates."""
import csv, sys
from pathlib import Path
from collections import defaultdict
from statistics import fmean

out=Path(sys.argv[1])
def load(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
if len(sys.argv)>2:
    rows=[]
    for path in map(Path,sys.argv[2:]):
        for row in load(path):
            tag=row['tag']
            if tag.split('-')[0] in ('TRACE','EXAMM12','EXAMM13') and tag.split('-',1)[1] in ('12-auto-0-1-8','21-auto-0-1-8'):
                for depth in (10,25,50):
                    row[f'deep{depth}_pct']=100*float(row[f'deep{depth}_g'])/float(row['aligned_g'])
                rows.append(row)
    save(out/'Automatic.csv',rows)
data=defaultdict(list)
for row in load(out/'Automatic.csv')+load(out/'Level.csv'):
    name,slats,*_=row.pop('tag').split('-')
    if -150.0001<=float(row['ms'])<=400.0001:
        data[int(slats),name].append({k:float(v) for k,v in row.items() if v})
assert len(data)==9
report=[]
for (slats,name),frames in sorted(data.items()):
    inc=12.5 if slats==17 else 1000/60
    assert len(frames)==1+round(550/inc)
    assert all(abs(f['ms']-(i*inc-150))<.0001 for i,f in enumerate(frames))
    rise=[f['deep10_pct'] for f in frames if f['ms']<=0]
    stop=frames[len(rise)-1]
    post=frames[len(rise)-1:]
    peak=max(post,key=lambda f:f['p95_mm'])
    report.append(dict(slats=slats,model=name,last150_mean_pct=fmean(rise),last150_peak_pct=max(rise),
        stop_pct=rise[-1],stop_g=stop['aligned_g'],stop_deep10_g=stop['deep10_g'],stop_height_mm=stop['p95_mm'],
        peak_ms=peak['ms'],p95_rise_mm=peak['p95_mm']-stop['p95_mm'],g_change_at_peak=peak['aligned_g']-stop['aligned_g'],
        peak_in_g=peak['new_g'],peak_out_g=peak['exited_g'],end_pct=frames[-1]['deep10_pct']))
save(out/'Transport.csv',report)
models={'TRACE':('#b35916','Local TRACE'),'EXAMM12':('#7857b3','EXAMM-12'),'EXAMM13':('#007871','EXAMM-13')}
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1140 825" width="1140" height="825" role="img"><title>Mass, height and overlap across three lifts</title>',
     '<rect width="1140" height="825" fill="#f8fafc"/><g font-family="Arial,sans-serif" fill="#193045">']
def text(x,y,s,size=14,anchor='start',weight=400):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>')
def line(x,y,X,Y,col,width=1):
    svg.append(f'<path d="M{x} {y} L{X} {Y}" stroke="{col}" stroke-width="{width}"/>')
text(32,40,'What changes when the scoop stops?',26,weight=700)
text(32,69,'1,850,398 grains   /   One lift per setting   /   Time in milliseconds relative to the stop',16)
for j,(color,title) in enumerate(models.values()):
    x=671+153*j
    line(x,37,x+22,37,color,4)
    text(x+29,42,title,15,weight=700)
for j,s in enumerate((12,21,17)):
    x=70+j*365
    text(x+150,108,str(s)+' slats  ·  '+('level' if s==17 else 'automatic'),18,'middle',700)
    for i,(field,title) in enumerate([('aligned_g','Mass in footprint (g)'),('p95_mm','Height, P95 (mm)'),('deep10_pct','Mass with deep overlap (%)')]):
        y=154+i*214
        text(x,y-15,title,15,weight=700)
        top=max(f[field] for m in models for f in data[s,m])
        unit=(100,10,20)[i]
        high=unit*(int(top/unit)+1) if i!=2 else 100
        def X(ms):return x+(ms+150)*300/550
        def Y(v):return y+150*(1-v/high)
        for v in (0,high/2,high):
            line(x,Y(v),x+300,Y(v),'#d1dde6')
            text(x-9,Y(v)+4,f'{v:g}',13,'end')
        line(X(0),y,X(0),y+150,'#708596',1.4)
        for ms in (-150,0,200,400):text(X(ms),y+169,str(ms),13,'middle')
        for m,(color,_) in models.items():
            points=' '.join(f"{X(f['ms']):.2f},{Y(f[field]):.2f}" for f in data[s,m])
            svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.7" stroke-linejoin="round"/>')
text(32,786,'Centres above the deck within the scoop footprint include airborne grains. Each panel has its own vertical scale.',15)
text(32,808,'Deep overlap exceeds 10% of combined radii. Only the level lift was held back from model selection.',15)
svg.append('</g></svg>')
(out/'Lift.svg').write_text('\n'.join(svg),encoding='utf8')
