"""CPU replay of packaged EXAMM artifacts. No training and no GPU needed."""
import csv,hashlib,json,sys
from pathlib import Path
import numpy as np
from compile_cell import compare,audit,shader,metrics
from impact import impacts
HERE=Path(__file__).resolve().parent

def check(condition,what):
    if not condition:raise ValueError(what)

def verify(directory,name,version):
    path=HERE.parent/directory/'Train/Native'
    info=json.loads((path/'audit.json').read_text())
    check(hashlib.sha256((path/'winner.bin').read_bytes()).hexdigest()==info['genome_sha256'],'genome hash')
    g,err=compare(path)
    check(err<1e-8,'native replay')
    check(g['inputs']==(10 if version==16 else 11) and g['parameters']==info['parameters'],'model')
    check(shader(g).strip()==(path/(name+'.hlsl')).read_text().strip(),'shader')
    rank=path/('validation.csv' if version==16 else 'impact-validation.csv')
    rows=list(csv.DictReader(rank.open()))
    check(len(rows)==(24 if version==16 else 12),'refit count')
    check(min(rows,key=lambda r:float(r['score']))['run']==info['chosen'],'selection')
    candidates=[]
    for log in sorted((path/'Search').glob('*/candidates.csv')):
        rows=list(csv.DictReader(log.open()))
        check(len(rows)==256,'population')
        best=min(rows,key=lambda r:float(r['fitness']))
        check(int(best['id'])==json.loads((log.parent/'winner.json').read_text())['id'],'island winner')
        candidates.extend(rows)
        steps=['refit1','refit2','refit3','pass1','pass2','pass3']
        if version==17:steps+=['step1','step2','step3']
        for step in steps:
            s=(log.parent/(step+'-run.log')).read_text()
            check('Gradient peak' in s and 'native_diff' in s,'incomplete gradient check')
    check(len(candidates)==1024,'search count')
    check(sum(float(x['fitness'])<100 for x in candidates)==info['eligible'],'eligible count')
    report=audit(g)
    if version==17:report['new_impact_audit']=metrics(g,impacts(276317,3000))
    for group,values in report.items():
        for k,v in values.items():
            check(np.isclose(v,info[group][k],rtol=1e-8,atol=1e-10),(version,group,k))
    print(directory,'PASS',info['chosen'],'maximum CPU replay error',err)

if __name__=='__main__':
    verify('19-EXAMM-16','FrictionNet',16)
    verify('20-EXAMM-17','Cell',17)
    check('torch' not in sys.modules,'unexpected training dependency')

