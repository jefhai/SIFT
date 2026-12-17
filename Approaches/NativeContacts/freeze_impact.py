"""Promote the best EXAMM refinement by combined validation score only."""
from pathlib import Path
import csv,json,sys,shutil,hashlib
from compile_cell import compare,validate,shader,audit,metrics
from impact import impacts

root=Path(sys.argv[1]).resolve()
dest=Path(__file__).resolve().parent.parent/'20-EXAMM-17/Train/Native'
rows=list(csv.DictReader((root/'Impact/rank.csv').open()))
assert len(rows)==12
choice=min(rows,key=lambda row:float(row['score']))
best=root/choice['run']
graph,err=compare(best)
assert abs(validate(graph,root/'Impact')[0]-float(choice['score']))<1e-10
parent=dest/'Initial'
parent.mkdir(exist_ok=True)
history=json.loads((dest/'audit.json').read_text())
if history['chosen'].startswith('Final/'):
    for name in ['audit.json','winner.bin','winner.json','reference.bin','Cell.hlsl','d3d.json']:
        if (dest/name).exists():shutil.copyfile(dest/name,parent/name)
original,_=compare(parent)
assert validate(graph,root/'Impact')[0]<validate(original,root/'Impact')[0]
for name in ['winner.bin','winner.json','reference.bin']:shutil.copyfile(best/name,dest/name)
for src in (root/'Impact').glob('17*/step*'):
    for name in ['config.json','run.log']:
        shutil.copyfile(src/name,dest/'Search'/src.parent.name/(src.name+'-'+name))
shutil.copyfile(root/'Impact/rank.csv',dest/'impact-validation.csv')
shutil.copyfile(root/'Impact/data/17/manifest.json',dest/'impact-data.json')
(dest/'Cell.hlsl').write_text(shader(graph))
history.update(chosen=choice['run'],genome_id=graph['id'],state_words=len(graph['state']),
    parameters=graph['parameters'],prediction_max_absolute_error=err,
    genome_sha256=hashlib.sha256((dest/'winner.bin').read_bytes()).hexdigest())
history.update(audit(graph))
history['new_impact_audit']=metrics(graph,impacts(276317,3000))
(dest/'audit.json').write_text(json.dumps(history,indent=2)+'\n')
print(history['test'],history['new_impact_audit'])
