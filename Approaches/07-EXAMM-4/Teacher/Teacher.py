"""Causal contact teacher for distillation. Fit only train, select only valid."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / 'Data'
HEADER = ['pair','step'] + [f'x{i}' for i in range(11)] + ['fn','ft']
LENGTH = 64
SEED = 5473

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def manifest(root):
    with (root/'manifest.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f))
    assert {r['split'] for r in rows} == {'train','valid','test'}
    assert len({r['folder'] for r in rows}) == len(rows)
    return rows

class Split:
    def __init__(self, root, cases, split):
        values, self.keys, self.families, self.sources = [], [], [], {}
        for case in cases:
            if case['split'] != split:
                continue
            name = case['folder']
            path = root/name/'contacts.csv'
            start = len(values)
            seen, previous = set(), None
            with path.open(encoding='utf-8-sig',newline='') as f:
                reader = csv.reader(f)
                if next(reader) != HEADER:
                    raise ValueError(f'Unexpected header in {path}')
                for row in reader:
                    if len(row) != len(HEADER):
                        raise ValueError(f'Malformed row in {path}')
                    pair, step = row[:2]
                    if int(step) != (len(values)-start) % LENGTH:
                        raise ValueError(f'Noncontiguous frame in {path}')
                    if int(step)==0:
                        if pair in seen:
                            raise ValueError(f'Duplicate contact ID in {path}')
                        seen.add(pair)
                        previous = pair
                        self.families.append(case['family'])
                    if pair != previous:
                        raise ValueError(f'Changed contact mid-sequence in {path}')
                    self.keys.append((name,pair,step))
                    values.append([float(x) for x in row[2:]])
            if len(values)-start != LENGTH*len(seen):
                raise ValueError(f'Incomplete episode in {path}')
            self.sources[name] = dict(rows=len(values)-start,sha256=digest(path))
        if not values:
            raise ValueError(f'No examples for {split}')
        matrix = torch.tensor(values,dtype=torch.float32).reshape(-1,LENGTH,13)
        assert torch.isfinite(matrix).all()
        self.x = matrix[:,:,:11].contiguous()
        self.y = matrix[:,:,11:].contiguous()
        assert (self.x[:,:,[2,6,7,10]]>0).all() and (self.y[:,:,0]>=0).all()
        self.families = np.array(self.families)

def basis(x):
    # Two dimensionless normal-load features. The network learns both gains.
    elastic = x[...,3]*x[...,6]
    rate = x[...,4]*x[...,8]*torch.sqrt(x[...,2]*x[...,6])
    return elastic,rate

class ContactTeacher(nn.Module):
    def __init__(self,width=64,layers=2):
        super().__init__()
        self.register_buffer('mean',torch.zeros(11))
        self.register_buffer('std',torch.ones(11))
        self.embed = nn.Sequential(nn.Linear(11,width),nn.SiLU())
        self.gru = nn.GRU(width,width,num_layers=layers,batch_first=True)
        self.head = nn.Sequential(nn.Linear(width*2,width),nn.SiLU(),nn.Linear(width,3))
        # No reference coefficients or previously observed forces enter the model.
        with torch.no_grad():
            self.head[-1].bias.copy_(torch.tensor([-1.5,.5,0.]))

    def forward(self,x,state=None):
        z = self.embed((x-self.mean)/self.std)
        h,state = self.gru(z,state)
        raw = self.head(torch.cat((z,h),dim=-1))
        e,v = basis(x)
        fn = F.relu(e*F.softplus(raw[...,0])+v*F.softplus(raw[...,1]))
        ft = fn*x[...,10]*torch.tanh(raw[...,2])
        return torch.stack((fn,ft),dim=-1),state

@torch.no_grad()
def infer(model,x,empty_history=False):
    # Every batch starts with fresh independent hidden vectors for all episodes.
    source = x.reshape(-1,1,11) if empty_history else x
    out = torch.cat([model(chunk)[0] for chunk in source.split(128)]).reshape(*x.shape[:2],2)
    assert torch.isfinite(out).all()
    assert (out[...,0]>=0).all() and (out[...,1].abs()<=x[...,10]*out[...,0]+1e-8).all()
    return out

def fit(train,valid,targets,epochs,width=64,layers=2,seed=SEED):
    torch.manual_seed(seed)
    model = ContactTeacher(width,layers)
    model.mean.copy_(train.x.mean((0,1)))
    model.std.copy_(train.x.std((0,1)).clamp_min(.015))
    scale = train.y.square().mean((0,1)).sqrt().clamp_min(1e-5)
    opt = torch.optim.AdamW(model.parameters(),lr=.004,weight_decay=1e-5)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt,epochs,eta_min=.0002)
    order = torch.Generator().manual_seed(seed+1)
    history,best,best_state = [],float('inf'),None
    begin = time.perf_counter()
    # Draw entire episodes. Keep the temporal order within each one.
    for epoch in range(1,epochs+1):
        model.train()
        for idx in torch.randperm(len(train.x),generator=order).split(48):
            opt.zero_grad(set_to_none=True)
            pred,_ = model(train.x[idx])
            err = (pred-targets[idx])/scale
            loss = err.square().mean()+.2*err.abs().mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
            opt.step()
        scheduler.step()
        model.eval()
        score = float(((infer(model,valid.x)-valid.y)/scale).square().mean())
        history.append(score)
        if score<best:
            best,best_epoch = score,epoch
            best_state = {k:v.clone() for k,v in model.state_dict().items()}
        if epoch==1 or not epoch%5 or epoch==epochs:
            print('epoch',epoch,'valid',round(score,7),'best',best_epoch,
                  'seconds',round(time.perf_counter()-begin,2),flush=True)
    model.load_state_dict(best_state)
    return model,dict(epochs=epochs,best_epoch=best_epoch,validation=history,
                      train_force_rms=scale.tolist(),seed=seed,
                      parameters=sum(p.numel() for p in model.parameters()))

def stats(pred,label):
    error = (pred.double()-label.double()).reshape(-1,2)
    return dict(rows=len(error),mae_mN=(32*error.abs().mean(0)).tolist(),
                rmse_mN=(32*error.square().mean(0).sqrt()).tolist())

def score(model,split):
    prediction = infer(model,split.x)
    family = {}
    for name in sorted(set(split.families)):
        mask = split.families==name
        family[name] = stats(prediction[mask],split.y[mask])
    return dict(**stats(prediction,split.y),reset_each_step=stats(infer(model,split.x,True),split.y),
                families=family,contacts=split.sources)

@torch.no_grad()
def checks(model,x):
    # Equivalent streaming, whole-episode, shuffled and isolated inferences.
    sample=x[:16]
    full,_=model(sample)
    state=None
    stream=[]
    for t in range(LENGTH):
        y,state=model(sample[:,t:t+1],state)
        stream.append(y)
    results={'stream':torch.cat(stream,1),'reordered':model(sample.flip(0))[0].flip(0),
             'isolated':torch.cat([model(q)[0] for q in sample.split(1)])}
    gaps = {k:float((p-full).abs().max()) for k,p in results.items()}
    assert max(gaps.values())<1e-5
    return gaps

def export_training(train,pred,path):
    rows=pred.reshape(-1,2).numpy()
    scratch=path.with_suffix('.partial')
    with scratch.open('w',newline='',encoding='utf-8') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['folder','pair','step','fn','ft'])
        for key,(n,t) in zip(train.keys,rows,strict=True):
            out.writerow([*key,format(n,'.9g'),format(t,'.9g')])
    with scratch.open(newline='',encoding='utf-8') as f:
        check=csv.reader(f)
        assert next(check)==['folder','pair','step','fn','ft']
        for key,y,row in zip(train.keys,rows,check,strict=True):
            assert tuple(row[:3])==key and np.array_equal(y,np.asarray(row[3:],dtype=np.float32))
    scratch.replace(path)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--data',type=Path,default=DATA)
    parser.add_argument('--output',type=Path,default=ROOT)
    parser.add_argument('--epochs',type=int,default=28)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    out=args.output
    out.mkdir(exist_ok=True,parents=True)
    cases=manifest(args.data)
    train,valid=(Split(args.data,cases,s) for s in ['train','valid'])
    print('Train and valid episodes:',len(train.x),len(valid.x),flush=True)
    weights=out/'weights.pt'
    path=out/'predictions.csv'
    if not args.verify:
        net,training=fit(train,valid,train.y,args.epochs)
        torch.save(dict(weights=net.state_dict(),training=training),weights)
    checkpoint=torch.load(weights,weights_only=True,map_location='cpu')
    net=ContactTeacher()
    net.load_state_dict(checkpoint['weights'])
    net.eval()
    check=checks(net,train.x)
    pred=infer(net,train.x)
    if args.verify:
        with path.open(newline='',encoding='utf-8') as f:
            reader=csv.reader(f)
            assert next(reader)==['folder','pair','step','fn','ft']
            for key,y,row in zip(train.keys,pred.reshape(-1,2).numpy(),reader,strict=True):
                assert tuple(row[:3])==key and np.array_equal(y,np.asarray(row[3:],dtype=np.float32))
    else:
        export_training(train,pred,path)
    print('Training predictions ready:',len(train.keys),digest(path),flush=True)
    # Test examples are first opened after freezing and exporting the train predictions.
    test=Split(args.data,cases,'test')
    report=dict(training=checkpoint['training'],max_inference_gaps=check,
                train=score(net,train),valid=score(net,valid),test=score(net,test),
                torch=str(torch.__version__),numpy=np.__version__,
                sha256={file.name:digest(file) for file in [weights,path,args.data/'manifest.csv',Path(__file__)]})
    for split in ('train','valid','test'):
        print(split,report[split]['rows'],'MAE, mN',report[split]['mae_mN'],'RMSE, mN',report[split]['rmse_mN'])
    if args.verify:
        saved=json.loads((out/'metrics.json').read_text())
        assert saved==report,'Metrics or hashes differ'
        print('PASS exact weight replay, training-only ordering, splits and metadata')
    else:
        (out/'metrics.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
if __name__=='__main__':
    main()
