"""Compare synchronized severe pairs and cluster the held-out proxy by seed."""
from pathlib import Path
import sys,csv,random
from collections import defaultdict
from statistics import fmean
source=Path(__file__).resolve().parents[1]
out=source/'Results'
def load(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name,rows):
    with (out/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
subset=defaultdict(list)
archive=source.parents[1]/'Documentation/Media/Solvers12/dense.csv'
for row in load(archive)+load(out/'Dense.csv'):
    if int(row['step'])%3:continue
    assert abs(float(row['state_seconds'])-int(row['step'])/120)<1.e-8
    subset[row['model']].append(row)
peaks=[]
for model,rows in subset.items():
    assert len(rows)==122
    counts=[int(f['over_50pct']) for f in rows]
    peaks.append(dict(model=model,mean_severe=fmean(counts),max_severe=max(counts),
        peak_step=rows[counts.index(max(counts))]['step'],nonzero=sum(c>0 for c in counts),
        max_leaks=max(int(f['leaks']) for f in rows)))
save('Peaks.csv',peaks)
meta={a['folder']:a for a in load(source/'Data/manifest.csv') if a['split']=='test'}
values=defaultdict(dict)
for row in load(out/'HeldOut.csv'):
    key=row['folder']
    values[key][row['model']]=float(row['rmse_mm'])
assert set(values)==set(meta) and len(values)==64
groups=defaultdict(list)
for key,item in values.items():
    groups[meta[key]['seed']].append((item['EXAMM12'],item['EXAMM13']))
assert len(groups)==16 and all(len(g)==4 for g in groups.values())
def compare(data):
    a,b=map(fmean,zip(*data))
    return dict(examm12_mm=a,examm13_mm=b,reduction_pct=100*(1-b/a))
rows=[dict(seed=k,**compare(v)) for k,v in groups.items()]
save('Groups.csv',rows)
rng=random.Random(13001)
sample=list(groups.values())
boot=sorted(compare([p for g in rng.choices(sample,k=16) for p in g])['reduction_pct'] for _ in range(10000))
print(compare([p for g in sample for p in g]),'improved groups',sum(r['reduction_pct']>0 for r in rows),
      '95% percentile interval',boot[249],boot[9749])
