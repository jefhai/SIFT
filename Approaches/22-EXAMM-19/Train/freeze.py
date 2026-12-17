"""Freeze the validation winner before evaluating any independent contact histories."""
from train import *
from endpoints import condition

def audit(dest):
    refined=dest==HERE and (HERE/"bounds.csv").exists()
    SCALE[2]=10/3 if refined else 5/3
    model,error=compare(dest)
    prev,_=compare(NATIVE.parent/'21-EXAMM-18/Train')
    report=dict(genome=model['id'],parameters=model['parameters'],state=model['state'],native_error=error,
        sha256=hashlib.sha256((dest/'winner.bin').read_bytes()).hexdigest())
    for label,raw in [('original',pack17(fixtures(SEED+2,2000))),('fresh',pack17(fixtures(184422,5000))),('impacts',impacts(184919,3000)),('unseen',pack17(fixtures(190913,5000)))]:
        data=encode(raw)
        x18=data.copy()
        x18[...,3:5]/=.6
        y18=np.clip(.5+replay(prev,x18)*np.array([.5,.5,1,1]),0,1)
        e18=np.sqrt(np.mean((y18-(raw[...,11:]+1)*.5)**2,axis=(0,1)))
        if refined:data=condition(data)
        e19=metrics(model,data)
        report[label]={'n':raw.shape[1],'18':e18.tolist(),'19':e19.tolist(),'19_reset':metrics(model,data,False).tolist(),
                        'relative_reduction':(1-e19/e18).tolist(),'mean_reduction':float(1-(e19/e18).mean())}
    return report
def emit(g):
    code=shader(g).replace('response17','response19')
    head,last=code.split('    result.law=')
    expr,tail=last.split(';',1)
    assert expr.startswith('0.5*(float4(') and expr.endswith('))')
    raw=expr[expr.rindex('float4('):-1]
    factor="3.333333333333" if (HERE/"bounds.csv").exists() else "1.666666666667"
    return head+'    result.law=clamp(float4(0.5,0.9,0.5,0.5)+float4(0.5,0.25,'+factor+',1.666666666667)*'+raw+',float4(0.0,0.0,0.0,0.0),float4(1.0,1.0,1.0,1.0));'+tail
def freeze(root,bounds=None):
    if not bounds and (HERE/"bounds.csv").exists():
        raise ValueError("Pass both the evolution and refinement directories to reproduce this cell")
    rows=list(csv.DictReader((root/'validation.csv').open()))
    run=min(rows,key=lambda r:float(r['fitness']))
    assert len(rows)==40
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
        for j in range(5):
            for f in ['config.json','run.log']:shutil.copyfile(root/'Fit'/src.parent.name/str(j)/f,sub/(str(j)+'-'+f))
    # Keep the selected first-stage graph for the separate CPU refinement.
    initial=HERE/'Initial'
    initial.mkdir(exist_ok=True)
    for name in ['winner.bin','winner.json','reference.bin']:shutil.copyfile(HERE/name,initial/name)
    (initial/'audit.json').write_text(json.dumps(audit(initial),indent=2)+'\n')
    if bounds:
        rows=list(csv.DictReader((bounds/'bounds.csv').open()))
        assert len(rows)==24
        run=min(rows,key=lambda r:(int(r['endpoint_failures']),float(r['mean_relative_rmse'])))
        assert int(run['endpoint_failures'])==0
        g,_=compare(bounds/run['run'])
        assert g['parameters']==191 and g['state']==[11]
        for name in ['winner.bin','winner.json','reference.bin']:shutil.copyfile(bounds/run['run']/name,HERE/name)
        shutil.copyfile(bounds/'bounds.csv',HERE/'bounds.csv')
        for i in range(8):
            folder=HERE/'Bounds'/str(i)
            folder.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(bounds/str(i)/'manifest.json',folder/'manifest.json')
            for j in range(3):
                for name in ['run.log','config.json']:shutil.copyfile(bounds/str(i)/str(j)/name,folder/(str(j)+'-'+name))
    (HERE/'Cell.hlsl').write_text(emit(g))
    report=audit(HERE)
    (HERE/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(run,report['original'])
def initial_only(root):
    rows=list(csv.DictReader((root/'validation.csv').open()))
    assert len(rows)==40
    best=min(rows,key=lambda r:float(r['fitness']))
    folder=HERE/'Initial'
    folder.mkdir(exist_ok=True)
    for name in ['winner.bin','winner.json','reference.bin']:
        shutil.copyfile(root/best['run']/name,folder/name)
    compare(folder)
    print('Initial validation winner',best['run'])

if __name__=='__main__':
    if sys.argv[1]=='--verify':
        old=json.loads((HERE/'audit.json').read_text())
        new=audit(HERE)
        assert new['sha256']==old['sha256'] and new['native_error']<1e-8
        for subset in ['original','fresh','impacts','unseen']:
            for name in ['18','19','19_reset']:np.testing.assert_allclose(new[subset][name],old[subset][name],rtol=1e-7)
        assert emit(compare(HERE)[0])==(HERE/'Cell.hlsl').read_text()
        print('CPU replay and cell export passed')
    elif sys.argv[-1]=='--initial':initial_only(Path(sys.argv[1]))
    else:freeze(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
