"""Pair each release replay with Relay and the corresponding TRACE appendix row."""
import csv,sys,json,hashlib
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
out=here/'Results'
out.mkdir(exist_ok=True)
sys.path.insert(0,str(here.parents[1]/'09-EXAMM-6'/'Paper'))
from paired import appendix
from records import sha256,SPLITS
official=Path(sys.argv[1])
paper=Path(sys.argv[2])
assert sha256(paper)=='6a3e4bd72575699ddcd2824b44830f183b2920f06e15e03d3ff9a847164104b1'
files=json.loads((here/'files.json').read_text())
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(p,items):
    with (out/p).open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]))
        w.writeheader();w.writerows(items)
def load(path):
    a=json.loads(path.read_text())
    d=a['dim']
    assert a['checkpoint']==files[f'checkpoints/sand{d}d/trace_{d}d_final.pt']
    assert a['data']==SPLITS[d].sha256 and a['position'][0]==0
    assert len(a['position'])==a['steps']+1
    assert abs(np.mean(a['position'])-a['metrics']['roll_avg'])<1e-6
    return a
ref=[];direct=[];curves=[];parity=[];grouped=[]
def check(first,second):
    x=load(first);y=load(second)
    assert not x['tree'] and y['tree']
    assert x['pred_hash']==y['pred_hash'],(first,second)
    parity.append(dict(dim=x['dim'],scene=x['trajectory'],steps=x['steps'],original_and_sorted_sha256=x['pred_hash']))
for d in [2,3]:
    pub=appendix(paper.read_text(encoding='utf8'),d)
    sift=rows(here.parent/'Sand'/'Results'/f'trajectories{d}.csv')
    assert len(pub['roll_avg'])==len(sift)==SPLITS[d].scenes
    for i,row in enumerate(sift):
        assert int(row['trajectory'])==i+1
        er=float(row['roll_avg']);reported=float(pub['roll_avg'][i])
        ref.append(dict(dim=d,scene=i+1,particles=int(row['particles']),relay=er,appendix=reported,
                        difference=er-reported,relay_final=float(row['final']),appendix_final=pub['final'][i]))
    a=np.array([float(r['roll_avg']) for r in sift])
    b=pub['roll_avg']
    print(d,'Appendix N',len(a),'mean',np.mean(b),'Relay',np.mean(a),'Relay lower',sum(a<b-.00005),'within rounding',sum(abs(a-b)<=.00005),'30%',sum(a<=.7*(b-.00005)),flush=True)
write('appendix.csv',ref)
if '--paper-only' in sys.argv:sys.exit()
check(official/'Original2/2-021.json',official/'Full2-3/2-021.json')
check(official/'Exact3/3-071.json',official/'Tree3/3-071.json')
write('parity.csv',parity)
for d in (2,3):
    paths=list(official.glob('Full2-*/*.json'))+list((official/'Original2').glob('*.json')) if d==2 else list((official/'Accelerated3').glob('*.json'))
    every={}
    for path in sorted(paths):
        obj=load(path)
        assert obj['dim']==d and obj['steps']==300
        key=obj['trajectory']
        if key in every:assert every[key]['pred_hash']==obj['pred_hash']
        every[key]=obj
    assert sorted(every)==(list(range(1,31)) if d==2 else [71])
    sift=rows(here.parent/'Sand'/'Results'/f'trajectories{d}.csv')
    for key,o in sorted(every.items()):
        s=sift[key-1];m=o['metrics']
        assert o['particles']==int(s['particles'])
        direct.append(dict(dim=d,scene=key,grains=o['particles'],relay=float(s['roll_avg']),trace=m['roll_avg'],
            relay_future=float(s['roll_future']),trace_future=m['roll_future'],relay_final=float(s['final']),trace_final=m['final'],
            relay_velocity=float(s['velocity_rmse']),trace_velocity=o['velocity_rmse'],accelerated=int(o['tree']),sha256=o['pred_hash']))
    for k in range(301):
        curves.append(dict(dim=d,step=k,observations=len(every),position=float(np.mean([x['position'][k] for x in every.values()])),
                          speed=float(np.mean([x['speed'][k-1] for x in every.values()])) if k else ''))
    for field in ('','_future','_final','_velocity'):
        vals=[r for r in direct if r['dim']==d]
        x=np.array([a['relay'+field] for a in vals]);y=np.array([a['trace'+field] for a in vals])
        item=dict(dim=d,metric=field.strip('_') or 'roll_avg',n=len(x),relay=float(x.mean()),trace=float(y.mean()),
                  relay_lower=int((x<y).sum()),relay_30pct_lower=int((x<=.7*y).sum()))
        grouped.append(item)
        print(item)
write('checkpoint.csv',direct)
write('curves.csv',curves)
write('summary.csv',grouped)
