"""Teacher-forced evaluation of both network stages on unseen panel paths and IDs."""
import sys
import numpy as np
import ctypes as ct
import csv,json
from pathlib import Path
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Train'))
from Model import Motion,source
root=Path(sys.argv[1]).resolve()
torch.set_num_threads(3)
gate=json.loads((source/'Gate'/'gate.json').read_text())
dll=ct.CDLL(str(root/'Gate'/'Extract.dll'))
dll.gatherGate.argtypes=[ct.c_int]*3+[ct.c_void_p]*5
dll.gatherGate.restype=ct.c_int

def load(folder):
    spec=json.loads((folder/'input.json').read_text())
    t,n=spec['frames'],spec['grains']
    p=np.fromfile(folder/'particles.bin',np.float32).reshape(t,n,4)
    poses=np.fromfile(folder/'pose.bin',np.float32).reshape(t,5)
    boxes=np.array(spec['boxes'],np.float32).reshape(-1,6)
    valid=np.ones((t,n),np.uint8)
    rows=np.empty((t-1,n,5),np.float32)
    size=dll.gatherGate(t,n,len(boxes),*[v.ctypes.data for v in (p,poses,boxes,valid,rows)])
    assert size==(t-1)*n
    prior=np.concatenate([np.fromfile(f,np.uint32) for f in (root/'Teacher').glob('*-train/ids.bin')])
    prior=np.concatenate([prior]+[np.fromfile(f,np.uint32) for f in (root/'Pressure'/'Raw').glob('*-train/ids.bin')])
    ids=np.fromfile(folder/'ids.bin',np.uint32)
    sample=np.load(root/'Samples'/(folder.name+'.npz'))
    ok=~np.isin(ids[sample['samples'][:,1]],prior)
    start,id=sample['samples'][ok].T
    data=sample['rows'][ok]
    features=rows[start[:,None]+np.arange(8),id[:,None]]
    x,y,g,w,d=features.transpose(2,0,1)
    assert np.allclose(np.linalg.norm(data[:,:,-3:],axis=2),d,atol=1e-5)
    w=w/(w+.04)
    logits=np.stack((x/(x+.04),y/(y+.04),y/(y+1),w*(.5-.125*g),w*(.5+.125*g)),2)@np.array(gate['weights'],np.float32)
    return torch.tensor(data), torch.tensor(logits>gate['cut'])

def norm(x):return torch.linalg.vector_norm(x,dim=-1)

@torch.no_grad()
def evaluate(model,rows,mask,mode):
    truth=rows[:,:,-3:]
    if mode=='zero': y=0*truth
    elif mode=='persistence': y=rows[:,:,20:23]
    else:
        if mode=='no_gate':mask=torch.ones_like(mask)
        step,score=model(rows,reset=mode=='reset',ablate=mode=='block_outputs',active=mask)
        y=step*(mask & (score>0)).unsqueeze(-1)
    e=norm(y-truth)
    active=norm(truth)>.04
    return [len(rows),e.mean().item(),e.square().mean().sqrt().item(),norm((y-truth).sum(1)).mean().item(),
            e[active].mean().item(),e[~active].mean().item(),e[norm(truth)>1].mean().item()]
cases=[load(f) for f in sorted((root/'Teacher').glob('*-test'))]
rows,active=(torch.cat(group) for group in zip(*cases))
with (source/'Results'/'heldout.csv').open('w',newline='') as out:
    writer=csv.writer(out)
    writer.writerow(['checkpoint','mode','windows','mean_mm','rms_mm','sum_error_8_mm','moving_mm','rest_mm','fast_mm'])
    for name in sys.argv[2:]:
        model=Motion()
        model.load_state_dict(torch.load(root/name/'best.pt',weights_only=True))
        for mode in ['normal','reset','no_gate','block_outputs','zero','persistence']:
            m=evaluate(model,rows,active,mode)
            writer.writerow([name,mode]+m)
            print(name,mode,*[round(x,6) for x in m])
