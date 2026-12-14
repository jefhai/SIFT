"""Verify hashes and reproduce the pilot, main fit and updated-edge replay on CPU."""
from Fit import *

def check(a,b):
    if isinstance(a,dict):
        assert set(a)==set(b), (a.keys(),b.keys())
        for k in a:check(a[k],b[k])
    else: np.testing.assert_allclose(a,b,rtol=1e-6,atol=1e-8)

def audit(root):
    with (here/'index.csv').open(newline='') as stream:
        index=list(csv.DictReader(stream))
    assert len(index)==len(set(r['input'] for r in index))==120
    assert len(list((here/'Inputs').glob('*/input.json')))==120
    cases={s:[] for s in ('train','valid','pilot','test')}
    pilot={s:[] for s in ('train','valid','test')}
    for i,r in enumerate(index):
        name=r['input']
        path=root/name
        meta=(path/'input.json').read_bytes()
        assert meta==(here/'Inputs'/name/'input.json').read_bytes()
        spec=json.loads(meta)
        assert int(name[:4])==i+1 and spec['seed']==int(r['seed']) and spec['split']==r['split']
        raw=(path/'trajectory.bin').read_bytes()
        assert hashlib.sha256(raw).hexdigest()==r['trajectory_sha256']
        p=np.frombuffer(raw,'<f4').reshape(T+1,144,4).astype(float)
        assert np.isfinite(p).all() and (p[:,:,1]-p[:,:,3]).min()>6
        cases[r['split']].append((spec,p))
        if i<72:
            pilot[r['split'] if i<60 else 'test'].append((spec,p))
    for label,bank in [('pilot',pilot),('fit',cases)]:
        report=json.loads((here/(label+'.json')).read_text())
        cfg=links(bank['train'])[0]
        cfg.update(search(bank['train']))
        if label=='pilot':cfg.pop('min_sender')
        check(report['parameters'],cfg)
        for split,rows in bank.items():
            check(links(rows,cfg)[1],report[split]['confidence'])
            check(replay(rows),report[split]['previous'])
            check(replay(rows,dict(min_sender=-1e6,**cfg) if label=='pilot' else cfg),report[split]['release'])
        print('Verified',label)
    extra=here.parent/'Train/edge.json'
    if extra.is_file():
        update=json.loads(extra.read_text())
        edge['centers'][0]+=update['centres']
        edge['weights'][0]+=update['weights']
        edge['band']=update['band']
        data={s:replay(cases[s],cfg) for s in ('valid','test')}
        data['edge_sha256']=hashlib.sha256(extra.read_bytes()).hexdigest()
        if '--save' in sys.argv:
            (here/'combined.json').write_text(json.dumps(data,indent=2)+'\n')
        else:
            prev=json.loads((here/'combined.json').read_text())
            assert prev.pop('edge_sha256')==data.pop('edge_sha256')
            check(prev,data)
        print('Combined test at 100 ms in mm',data['test']['40']['rmse_mm'])

if __name__=='__main__':audit(Path(sys.argv[1]))
