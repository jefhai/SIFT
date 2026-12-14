"""Measure conditional transfer on teacher inputs and compare shader outputs to PyTorch."""
from pathlib import Path
import sys,subprocess,json
import numpy as np
import torch as t
scene=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(scene/'Train'))
from Pulse import Directed,work,own
def norm(a):return np.linalg.norm(a,axis=-1)

@t.no_grad()
def test(split):
    x=np.fromfile(work/(split+'.dat'),'f').reshape(-1,32,46)
    extra=np.fromfile(work/(split+'.geometry'),'f').reshape(-1,32,3)
    records=work/'recorded.f32';out=work/'results.f32'
    np.concatenate([x,extra],2).tofile(records)
    subprocess.run([work/'Replay.exe',records,out],check=True,cwd=scene)
    shader=np.fromfile(out,'f').reshape(-1,32,4)
    assert np.isfinite(shader).all()
    z=json.loads((scene/'Train'/'pulse.json').read_text())
    net=Directed(z['width'])
    net.load_state_dict({k:t.tensor(v) for k,v in z.items() if '.' in k})
    y=t.from_numpy(x.copy())
    active=(y[:,:,4]<20*own)&(y[:,:,19]>.014)&(y[:,:,45]==0)
    y[:,:,19]*=active
    v,l,_=net(y)
    accepted=((l>0)&(t.linalg.vector_norm(v,dim=2)>.006)&active).numpy()
    v=v.numpy()
    active=active.numpy()
    err=norm(v-shader[:,:,:2])[active]
    accepted_gpu=shader[:,:,2]>0
    query=shader[:,:,3]>0
    pred=shader[:,:,:2]*accepted_gpu[:,:,None]
    signal=norm(x[:,:,41:43])
    target=x[:,:,43:45]
    mag=norm(target)
    slow=(x[:,:,4]<20*own)&(x[:,:,45]==0)
    indirect=(x[:,:,40]==2)&slow&(signal>.012)
    silent=slow&(mag<.001)
    def stats(mask):
        return dict(rows=int(mask.sum()),evaluated=int(query[mask].sum()),accepted=int(accepted_gpu[mask].sum()),
                    aligned=int(((pred*target).sum(2)[mask]>0).sum()),zero_predictor_mm=float(mag[mask].mean()),
                    branch_mm=float(norm(pred-target)[mask].mean()))
    assert not (query!=active).any()
    assert err.max()<.001 and (accepted!=accepted_gpu).sum()<10
    return dict(split=split,windows=len(x),steps=int(query.size),evaluated=int(active.sum()),
                max_difference_mm=float(err.max()),mean_difference_mm=float(err.mean()),
                different_decisions=int((accepted!=accepted_gpu).sum()),indirect=stats(indirect),quiet=stats(silent))

rows=[test(split) for split in ['valid','test']]
print(rows)
(scene/'Results'/'replay.json').write_text(json.dumps(rows,indent=2)+'\n')
