'Freeze the CPU validation winner before GPU tests.'
from train import *

def audit(dest):
    model,error=compare(dest)
    prev,_=compare(NATIVE.parent/'22-EXAMM-19/Train')
    report=dict(genome=model['id'],parameters=model['parameters'],state=model['state'],native_error=error,
        sha256=hashlib.sha256((dest/'winner.bin').read_bytes()).hexdigest())
    for label,raw in [('original',pack17(fixtures(SEED+2,2000))),('fresh',pack17(fixtures(184422,5000))),('impacts',impacts(184919,3000)),('unseen',pack17(fixtures(200712,5000)))]:
        data=encode(raw)
        e19=metrics(prev,data)
        e20=metrics(model,data)
        report[label]={'n':raw.shape[1],'19':e19.tolist(),'20':e20.tolist(),'20_reset':metrics(model,data,False).tolist(),
                        'relative_reduction':(1-e20/e19).tolist(),'mean_reduction':float(1-(e20/e19).mean())}
    return report
def emit(g):
    code=shader(g).replace('response17','response20')
    head,last=code.split('    result.law=')
    expr,tail=last.split(';',1)
    assert expr.startswith('0.5*(float4(') and expr.endswith('))')
    raw=expr[expr.rindex('float4('):-1]
    factor="3.333333333333"
    return head+'    result.law=clamp(float4(0.5,0.9,0.5,0.5)+float4(0.5,0.25,'+factor+',1.666666666667)*'+raw+',float4(0.0,0.0,0.0,0.0),float4(1.0,1.0,1.0,1.0));'+tail
def freeze(root):
    rows=list(csv.DictReader((root/'validation.csv').open()))
    run=min(rows,key=lambda r:(int(r['boundary_misses']),float(r['fitness'])))
    assert len(rows)==40 and int(run['boundary_misses'])==0
    source=root/run['run']
    g,_=compare(source)
    assert 0<len(g['state'])<=1 and g['parameters']<=160
    for f in ['winner.bin','winner.json','reference.bin']:shutil.copyfile(source/f,HERE/f)
    shutil.copyfile(root/'validation.csv',HERE/'validation.csv')
    shutil.copyfile(root/'data/17/manifest.json',HERE/'manifest.json')
    for src in sorted((root/'Search').glob('*/candidates.csv')):
        sub=HERE/'Search'/src.parent.name
        sub.mkdir(exist_ok=True,parents=True)
        for f in ['config.json','candidates.csv','winner.bin','winner.json','run.log']:shutil.copyfile(src.parent/f,sub/f)
        for j in range(5):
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
        for subset in ['original','fresh','impacts','unseen']:
            for name in ['19','20','20_reset']:np.testing.assert_allclose(new[subset][name],old[subset][name],rtol=1e-7)
        assert emit(compare(HERE)[0])==(HERE/'Cell.hlsl').read_text()
        print('CPU replay and cell export passed')
    else:freeze(Path(sys.argv[1]))
