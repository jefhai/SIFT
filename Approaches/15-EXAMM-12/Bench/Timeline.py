"""Compare only aligned 40 Hz states from the five-solver dense monitor."""
import csv,math,sys
from TrialVerify import check
from pathlib import Path
dst=Path(__file__).resolve().parents[3]/'Documentation/Media/Solvers12'
if len(sys.argv)>1:
    root=Path(sys.argv[1])
    paths=[root/'dense.csv' if root.is_dir() else root]
    if len(sys.argv)>2:
        dst=Path(sys.argv[2])
else:
    paths=[dst/'dense.csv']
dst.mkdir(exist_ok=True, parents=True)
records=[]
for f in paths:
    check(f)
    with f.open() as stream:records+=list(csv.DictReader(stream))
def write(path,rows):
    with path.open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
models=[('Grain','Grain GPU','#cf6524'),('TRACE','Compact TRACE','#6a56bb'),
        ('EXAMM10','EXAMM - 10','#77349B'),('EXAMM11','EXAMM - 11','#A12C43'),
        ('EXAMM12','EXAMM - 12','#00716A')]
if len(records)!=1840:raise ValueError('Require a complete dense run with five solvers')
stats=[]
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 660" width="1040" height="660" role="img" aria-labelledby="title">',
     '<title id="title">Severe overlapping pairs and grains above 75 mm sampled at shared 40 Hz instants in separate full-bed runs</title>',
     '<rect width="1040" height="660" rx="16" fill="#f6f8fa"/>',
     '<g font-family="Segoe UI,Arial,sans-serif" fill="#182c40">']
def label(x,y,txt,size=14,anchor='start',w=400,color='#233a4c'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{w}" fill="{color}">{txt}</text>')
def line(x,y,X,Y,color='#d7dee4',width=1):
    svg.append(f'<path d="M{x} {y}L{X} {Y}" stroke="{color}" stroke-width="{width}"/>')
def X(k):return round(99+890*k/368,2)
ceiling=max(40000,4000*math.ceil(max(int(r['above75']) for r in records)/4000))
def Y(v,i):return round(344-178*math.log10(1+v)/6 if i==0 else 568-172*v/ceiling,2)
label(42,44,'What the last frame misses',28,w=700)
label(42,72,'1,850,398 grains   /   12 slats   /   122 matched instants per solver   /   one separate run per curve',16)
label(42,143,'Pairs overlapping by more than half the sum of radii',17,w=650)
label(990,143,'log scale of 1 + count',14,'end')
label(42,382,'Grain centres above 75 mm',17,w=650)
for i,levels in enumerate(([0,9,99,999,9999,99999,999999],[round(ceiling*i/4) for i in range(5)])):
    for v in levels:
        y=Y(v,i)
        line(99,y,989,y)
        label(89,y+5,f'{v:,}',13,'end')
for frame in [0,18,42,74,100,124,165,184]:
    x=X(2*frame)
    for a,b in [(166,344),(396,568)]:line(x,a,x,b)
    label(x,592,str(frame),14,'middle')
label(545,620,'Simulated frame  ·  60 frames per second',14,'middle',600)
label(545,644,'Only coincident states are shown. The last shared instant is frame 183. See dense.csv for all requests.',14,'middle')
for i,(model,name,color) in enumerate(models):
    x=72+i*190
    line(x,105,x+30,105,color,4);label(x+40,110,name,16,w=600,color=color)
    rows=[row for row in records if row['model']==model]
    if len(rows)!=368:raise ValueError('Missing profile for '+model)
    rows=[row for row in rows if int(row['step'])%3==0]
    if len(rows)!=122:raise ValueError('Expected 122 matched samples')
    counts=[int(r['over_50pct']) for r in rows]
    leaks=[int(r['leaks']) for r in rows]
    stats.append(dict(model=model,peak_severe=max(counts),peak_input_step=3*(1+counts.index(max(counts))),
                      nonzero_steps=sum(c>0 for c in counts),mean_severe=sum(counts)/len(counts),
                      step366_severe=counts[-1],peak_tray=max(leaks),peak_elevated=max(int(r['above75']) for r in rows)))
    for j,col in enumerate(('over_50pct','above75')):
        points=' '.join(f"{X(int(r['step']))},{Y(int(r[col]),j)}" for r in rows)
        if min(float(pair.split(',')[1]) for pair in points.split())<[165,395][j]:raise ValueError('Exceeds scale')
        svg.append(f'<polyline fill="none" stroke="{color}" stroke-width="2.3" stroke-linejoin="round" opacity=".9" points="{points}"/>')
svg.append('</g></svg>')
if len(sys.argv)>1:write(dst/'dense.csv',records)
write(dst/'peaks.csv',stats)
(dst/'Stroke.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
for row in stats:print(row)
