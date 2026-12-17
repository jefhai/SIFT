"""Freeze both selected EXAMM genomes before opening test splits."""
import csv,hashlib,sys,shutil,json
from compile_cell import compare,validate,audit,shader
from pathlib import Path

HERE=Path(__file__).resolve().parent
root=Path(sys.argv[1])
frozen=[]
for v,approach,name in [(16,'19-EXAMM-16','FrictionNet'),(17,'20-EXAMM-17','Cell')]:
    ranking=root/str(v)/'rank.csv'
    rows=list(csv.DictReader(ranking.open()))
    assert len(rows)==24 and all(row['run'].split('/')[0] in ('Fit','Final') for row in rows)
    first=rows[0]
    selected=root/first['run']
    seed=first['run'].split('/')[1]
    graph,delta=compare(selected)
    assert abs(validate(graph,root)[0]-float(first['score']))<1e-9
    dest=HERE.parent/approach/'Train'/'Native'
    dest.mkdir(exist_ok=True,parents=True)
    for file in ['winner.bin','winner.json','reference.bin']:
        shutil.copyfile(selected/file,dest/file)
    shutil.copyfile(ranking,dest/'validation.csv')
    shutil.copyfile(root/'data'/str(v)/'manifest.json',dest/'data.json')
    (dest/(name+'.hlsl')).write_text(shader(graph))
    total=0;unique=set()
    for folder in sorted((root/'Search').glob(str(v)+'???')):
        records=list(csv.DictReader((folder/'candidates.csv').open()))
        assert len(records)==256
        entries=[r for r in records if float(r['fitness'])<100.]
        ident=json.loads((folder/'winner.json').read_text())['id']
        assert int(min(entries,key=lambda r:float(r['fitness']))['id'])==ident
        unique.update(r['topology'] for r in entries)
        total+=len(entries)
        audit_path=dest/'Search'/folder.name
        audit_path.mkdir(exist_ok=True,parents=True)
        for f in ['config.json','candidates.csv','winner.bin','winner.json','run.log']:
            shutil.copyfile(folder/f,audit_path/f)
        for phase,label in [('Fit','refit'),('Final','pass')]:
            for i in [1,2,3]:
                path=root/phase/folder.name/(label+str(i))
                for ext in ['config.json','run.log']:
                    shutil.copyfile(path/ext,audit_path/(path.name+'-'+ext))
    report=dict(exact='16c19994e5cab1869fd50ec7b2a78edc62af8b32',candidate_count=1024,eligible=total,
                eligible_topologies=len(unique),chosen=first['run'],genome_id=graph['id'],state_words=len(graph['state']),
                parameters=graph['parameters'],prediction_max_absolute_error=delta,
                genome_sha256=hashlib.sha256((dest/'winner.bin').read_bytes()).hexdigest())
    frozen.append((dest,graph,report))
for dest,graph,report in frozen:
    report.update(audit(graph))
    (dest/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(dest.parent.parent.name,report['chosen'],report['genome_id'],report['test'])

