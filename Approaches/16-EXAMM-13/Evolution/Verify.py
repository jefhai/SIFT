"""Independent PyTorch check of V13 per-winner motion scores, without test data."""
import csv,json,sys
from pathlib import Path
import numpy as np
import torch
here=Path(__file__).resolve().parent
approaches=here.parents[1]
sys.path.insert(0,str(approaches/'13-EXAMM-10/Train'))
from Model import Motion
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.set_default_dtype(torch.float64)
folder=Path(sys.argv[1])
meta=json.loads((folder/'sources.json').read_text())
indices=meta['sources']['valid']['materials']['DEM']['indices']
data=np.memmap(Path(sys.argv[2])/'valid.bin',mode='r',dtype='<f4').reshape(-1,32,47)
x=torch.from_numpy(data[indices].astype(float))
m=(x[:,:,39]>.05)&(x[:,:,36]>.25)&(x[:,:,13]<.5)
assert m.sum().item()==meta['sources']['valid']['materials']['DEM']['rising_steps']
ref=json.loads((approaches/'15-EXAMM-12/Train/motion.json').read_text())

@torch.no_grad()
def measure(model):
    y,a,_=model(x,x.new_ones(len(x)))
    d=y*(a>0).unsqueeze(-1)-x[:,:,44:]
    err=d.norm(dim=-1)
    return dict(vector_mm=err.mean().item(),carry_mm=err[m].mean().item(),drift_mm=d[:,:,1].sum(1).abs().mean().item())

out=[]
for q in sorted(folder.glob('Node-*')):
    audit=json.loads((q/'audit.json').read_text())
    model=Motion(q/'winner.json')
    model.head.load_state_dict(Motion(approaches/'15-EXAMM-12/Train/motion.json').head.state_dict())
    model.drift.data.copy_(torch.tensor(ref['drift']))
    result=measure(model)
    best=audit['best']
    diff=max(abs(float(best[k])-v) for k,v in result.items())
    assert diff<1.e-8,diff
    out.append(dict(source=q.name,id=best['id'],state_words=len(model.state),**result,max_error_mm=diff))
    print(out[-1])
    if meta['chosen']==q.name:
        actual=measure(Motion(folder/'motion.json'))
        assert result==actual
with (folder/'replay.csv').open('w',newline='') as fp:
    w=csv.DictWriter(fp,fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
