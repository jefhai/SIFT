"""Pick on validation only. The audit command runs after winners are frozen."""
from compile_cell import compare,validate,shader
from pathlib import Path
import csv,json,sys,shutil,hashlib
root=Path(sys.argv[1])
for v in (16,17):
    trials=[]
    for group in sys.argv[2:]:
        for model in sorted((root/group).rglob('winner.json')):
            graph,delta=compare(model.parent)
            if graph['inputs']!=10+(v==17): continue
            score,values=validate(graph,root)
            trials.append(dict(run=model.parent.relative_to(root).as_posix(),score=score,native_delta=delta,**values))
    if not trials:continue
    trials.sort(key=lambda row:row['score'])
    for row in trials[:4]: print(row['run'],*[f'{float(val):.6g}' for k,val in list(row.items())[1:]])
    with (root/str(v)/'rank.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,list(trials[0]));w.writeheader();w.writerows(trials)

