"""CPU-only supervised controls on exactly the histories used by EXAMM."""
import os
for name in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[name]='1'
os.environ['CUDA_VISIBLE_DEVICES']=''
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'Evolution'))
from Samples import *
import torch
from torch import nn
import json

torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True)

class Control(nn.Module):
    def __init__(self,width,layers):
        super().__init__()
        self.gru=nn.GRU(11,width,layers,batch_first=True)
        self.head=nn.Linear(width,2)
    def forward(self,x):
        return torch.tanh(self.head(self.gru(x)[0]))

def pack(rows):
    lengths = torch.tensor([len(r[3]) for r in rows])
    def pad(index):
        return nn.utils.rnn.pad_sequence([torch.tensor(r[index],dtype=torch.float32)
                                           for r in rows],batch_first=True)
    return pad(3),pad(4),torch.arange(int(lengths.max()))[None,:]<lengths[:,None]

@torch.no_grad()
def predict(net,rows):
    # Split long test sets into manageable batches of complete histories.
    net.eval()
    out=[]
    for i in range(0,len(rows),128):
        x,_,mask=pack(rows[i:i+128])
        out.append(net(x)[mask].numpy())
    return np.concatenate(out)

def train(data,val,seed,width,layers,epochs,rate,dest):
    torch.manual_seed(seed)
    model=Control(width,layers)
    opt=torch.optim.AdamW(model.parameters(),lr=rate)
    x,y,mask=pack(data)
    vx,vy,vmask=pack(val)
    best=float('inf')
    for epoch in range(epochs):
        model.train()
        for ids in torch.randperm(len(data)).split(80):
            opt.zero_grad(set_to_none=True)
            err=(model(x[ids])-y[ids]).square().sum(2)
            loss=((err*mask[ids]).sum(1)/mask[ids].sum(1)).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),2.)
            opt.step()
        with torch.no_grad():
            model.eval()
            err=(model(vx)-vy).square().sum(2)
            score=float(((err*vmask).sum(1)/vmask.sum(1)).mean())
            if score<best:
                best=score
                info=dict(seed=seed,width=width,layers=layers,epochs=epochs,lr=rate,
                          selected_epoch=epoch+1,validation=score,
                          parameters=sum(p.numel() for p in model.parameters()))
                torch.save(dict(weights=model.state_dict(),info=info),dest)
    return info

def restore(path):
    saved=torch.load(path,map_location='cpu',weights_only=True)
    params=saved['info']
    model=Control(params['width'],params['layers'])
    model.load_state_dict(saved['weights'])
    return model

def main(folder):
    folder.mkdir(parents=True,exist_ok=False)
    data=load('train',8)
    val=load('valid',10)
    report={}
    for name,seed,width,layers,epochs,rate in [('Teacher',5039,32,2,32,.006)]+[
            ('GRU-'+str(x),x,2,1,8,.045) for x in SEEDS]:
        path=folder/(name+'.pt')
        info=train(data,val,seed,width,layers,epochs,rate,path)
        model=restore(path)
        report[name]=dict(**info,sha256=digest(path),valid=metrics(val,predict(model,val)))
        print(name,info['selected_epoch'],info['parameters'],flush=True)
        if name=='Teacher':
            keys=[f'{f}/{gid}/{pair}/{i}' for f,gid,pair,x,*_ in data for i in range(len(x))]
            predictions=predict(model,data)
            assert len(predictions)==len(keys)
            np.savez_compressed(folder/'targets.npz',keys=np.array(keys),targets=predictions)
    (folder/'training.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    main(Path(sys.argv[1]))
