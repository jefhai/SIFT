"""Freeze on validation, then audit EXAMM-17 and EXAMM-18 on identical inputs."""
from train import *
def audit(dest):
    model,error=compare(dest)
    prev,_=compare(NATIVE.parent/'20-EXAMM-17/Train/Native')
    report=dict(genome=model['id'],parameters=model['parameters'],state=model['state'],native_error=error,
        sha256=hashlib.sha256((dest/'winner.bin').read_bytes()).hexdigest())
    for label,raw in [('original',pack17(fixtures(SEED+2,2000))),('fresh',pack17(fixtures(184422,5000))),('impacts',impacts(184919,3000))]:
        data=encode(raw)
        report[label]={'n':raw.shape[1],'17':metrics17(prev,raw),'18':metrics(model,data,deployed=True).tolist(),'18_reset':metrics(model,data,False,deployed=True).tolist()}
    return report
def metrics17(g,a):
    return (np.sqrt(((replay(g,a)-a[...,11:])**2).mean(axis=(0,1)))*.5).tolist()
def emit(g):
    code=shader(g).replace('response17','response18')
    head,last=code.split('    result.law=')
    expr,tail=last.split(';',1)
    return head+'    result.law='+expr+';\n    result.law.zw=clamp(result.law.zw*2.0-float2(0.5,0.5),float2(0.0,0.0),float2(1.0,1.0));'+tail
def freeze(root):
    rows=list(csv.DictReader((root/'validation.csv').open()))
    run=min(rows,key=lambda r:float(r['fitness']))
    assert len(rows)==32
    source=root/run['run']
    g,_=compare(source)
    assert 0<len(g['state'])<=1 and g['parameters']<=224
    for f in ['winner.bin','winner.json','reference.bin']:shutil.copyfile(source/f,HERE/f)
    shutil.copyfile(root/'validation.csv',HERE/'validation.csv')
    shutil.copyfile(root/'data/17/manifest.json',HERE/'manifest.json')
    for src in sorted((root/'Search').glob('*/candidates.csv')):
        sub=HERE/'Search'/src.parent.name
        sub.mkdir(exist_ok=True,parents=True)
        for f in ['config.json','candidates.csv','winner.bin','winner.json','run.log']:shutil.copyfile(src.parent/f,sub/f)
        for j in range(4):
            for f in ['config.json','run.log']:shutil.copyfile(root/'Fit'/src.parent.name/str(j)/f,sub/(str(j)+'-'+f))
    (HERE/'Cell.hlsl').write_text(emit(g))
    report=audit(HERE)
    (HERE/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(run,report['original'])
if __name__=='__main__':
    if sys.argv[1]=='--verify':
        old=json.loads((HERE/'audit.json').read_text())
        new=audit(HERE)
        assert new['sha256']==old['sha256'] and new['native_error']<1e-8
        for subset in ['original','fresh','impacts']:
            for name in ['17','18','18_reset']:np.testing.assert_allclose(new[subset][name],old[subset][name],rtol=1e-7)
        assert emit(compare(HERE)[0])==(HERE/'Cell.hlsl').read_text()
        print('CPU replay and cell export passed')
    else:freeze(Path(sys.argv[1]))
