"""Replay one archived test trajectory with recompiled inference, without training."""
from Score import *

def replay(work,data,d,j):
    out=here/'Results'
    old=json.loads((out/f'fixed{d}.json').read_text())
    frozen=json.loads((out/f'locked{d}.json').read_text())
    def digests(p):
        lf=p.read_bytes().replace(b'\r\n',b'\n')
        return {hashlib.sha256(data).hexdigest()for data in (lf,lf.replace(b'\n',b'\r\n'))}
    assert frozen['dim']==d and frozen['first_stage'] in digests(out/f'fixed{d}.json')
    assert old['hashes']['Relay.cpp'] in digests(here/'Relay.cpp')
    assert frozen['selection'] in digests(out/f'choose{d}.csv')
    used=[r for r in rows(out/f'choose{d}.csv') if r['candidate']==frozen['candidate']]
    w=np.asarray(frozen['weights'],'f')
    assert used and all(np.array_equal(w,np.asarray([r[k]for k in frozen['parameters']],'f'))for r in used)
    path,offsets=index_test(data,d)
    assert 1<=j<=len(offsets)
    x=read_scene(path,offsets[j-1],d)
    y=Relay(work)(x[:2],w,300,frozen['layers'])
    assert y is not None and np.isfinite(y).all()
    a=rows(out/f'trajectories{d}.csv')[j-1]
    assert j==int(a['trajectory']) and x.shape[1]==int(a['particles'])
    b=metrics(y,x[1:])
    b['velocity_rmse']=float(speed(y,x[1:]).mean())
    print('Identical binary digest',old['hashes']['Relay.dll']==sha256(work/'Relay.dll'))
    for k in ('roll_avg','final','velocity_rmse'):
        print(k,'current',b[k],'recorded',float(a[k]),'difference',b[k]-float(a[k]))
    return y
if __name__=='__main__':
    replay(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]))
