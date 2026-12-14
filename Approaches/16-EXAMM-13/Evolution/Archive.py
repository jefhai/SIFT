"""Collect portable warm starts and learning curves into a new, empty archive."""
from pathlib import Path
import argparse,csv,json,shutil
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('out',type=Path)
p.add_argument('runs',nargs='+',type=Path)
a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=False)
records=[]
for run in a.runs:
    with (run/'training.csv').open() as f:
        source=csv.DictReader(f)
        fields=source.fieldnames
        log=list(source)
    assert set(x['arm'] for x in log)=={'GRU','Reset','EXACT','Fixed12'}
    widths=set(x['width_mm'] for x in log)
    assert len(widths)==1
    width=widths.pop()
    records.extend(log)
    for name,path in [('EXACT',run),('Fixed12',run/'Fixed12')]:
        cfg=json.loads((path/'motion.json').read_text())
        rows=[x for x in log if x['arm']==name and int(x['updates'])>0]
        def selection(r):return float(r['validation_score'])+.35*float(r['lift_step_mm'])+.1*abs(float(r['lift_bias_y_mm']))
        best=min(rows,key=selection)
        assert cfg['refit']['steps']==int(best['updates'])
        assert cfg['bed_width_mm']==float(width)
        shutil.copyfile(path/'motion.json',a.out/(name+'-'+width+'.json'))
        print(name,width,best['updates'],best['mean_step_mm'],best['lift_step_mm'])
with (a.out/'curves.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=fields)
    w.writeheader()
    w.writerows(records)
