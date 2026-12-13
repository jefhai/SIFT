"""A separate 120 Hz audit. No GPU timings are estimated from these runs."""
import csv,math,sys
from pathlib import Path
dst=Path(__file__).resolve().parents[1]/'Results'
if len(sys.argv)>1:
    root=Path(sys.argv[1])
    paths=[root/n/'dense.csv' for n in ['MonitorGrain','Monitor']]
else:
    paths=[dst/'dense.csv']
records=[]
for f in paths:
    with f.open() as stream:records+=list(csv.DictReader(stream))
def write(path,rows):
    with path.open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
models=[('Grain','Grain GPU','#cf6524'),('TRACE','Compact TRACE','#6a56bb'),
        ('EXAMM8','EXAMM - 8','#566577'),('EXAMM9','EXAMM - 9','#008477')]
assert len(records)==1472
stats=[]
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 660" width="1040" height="660" role="img" aria-labelledby="title">',
     '<title id="title">Severe overlapping pairs and grains above 75 mm sampled every 1/120 second in separate full-bed runs</title>',
     '<rect width="1040" height="660" rx="16" fill="#f6f8fa"/>',
     '<g font-family="Segoe UI,Arial,sans-serif" fill="#182c40">']
def label(x,y,txt,size=14,anchor='start',w=400,color='#233a4c'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{w}" fill="{color}">{txt}</text>')
def line(x,y,X,Y,color='#d7dee4',width=1):
    svg.append(f'<path d="M{x} {y}L{X} {Y}" stroke="{color}" stroke-width="{width}"/>')
def X(k):return round(99+890*k/368,2)
def Y(v,i):return round(344-178*math.log10(1+v)/6 if i==0 else 568-172*v/40000,2)
label(42,44,'What the last frame misses',28,w=700)
label(42,72,'1,850,398 grains   /   12 slats   /   368 observations per solver   /   one separate run per curve',16)
label(42,143,'Pairs overlapping by more than half the sum of radii',17,w=650)
label(990,143,'log scale of 1 + count',14,'end')
label(42,382,'Grain centres above 75 mm',17,w=650)
for i,levels in enumerate(([0,9,99,999,9999,99999,999999],[0,10000,20000,30000,40000])):
    for v in levels:
        y=Y(v,i)
        line(99,y,989,y)
        label(89,y+5,f'{v:,}',13,'end')
for frame in [0,18,42,74,100,124,165,184]:
    x=X(2*frame)
    for a,b in [(166,344),(396,568)]:line(x,a,x,b)
    label(x,592,str(frame),14,'middle')
label(545,620,'Simulated frame  ·  60 frames per second',14,'middle',600)
label(545,644,'The stroke starts at frame 18, sweeps through 74, lifts to 100, holds to 124 and then tips.',14,'middle')
for i,(model,name,color) in enumerate(models):
    x=100+i*224
    line(x,105,x+30,105,color,4);label(x+40,110,name,16,w=600,color=color)
    rows=[row for row in records if row['model']==model]
    assert [int(r['step']) for r in rows]==list(range(1,369))
    assert [int(r['step']) for r in rows if int(r['cpu_checked'])]==[148,202,368]
    counts=[int(r['over_50pct']) for r in rows]
    leaks=[int(r['leaks']) for r in rows]
    stats.append(dict(model=model,peak_severe=max(counts),peak_step=1+counts.index(max(counts)),
                      nonzero_steps=sum(c>0 for c in counts),mean_severe=sum(counts)/len(counts),
                      last_severe=counts[-1],peak_tray=max(leaks),peak_elevated=max(int(r['above75']) for r in rows)))
    for j,col in enumerate(('over_50pct','above75')):
        points=' '.join(f"{X(int(r['step']))},{Y(int(r[col]),j)}" for r in rows)
        assert min(float(pair.split(',')[1]) for pair in points.split())>=[165,395][j]
        svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.3" stroke-linejoin="round" opacity=".9" points="{points}"/>')
svg.append('</g></svg>')
if len(paths)>1:write(dst/'dense.csv',records)
write(dst/'peaks.csv',stats)
(dst/'Stroke.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
for row in stats:print(row)
