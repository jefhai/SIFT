"""Fixed-architecture paired test of the soft targets, independent of EXAMM search."""
import argparse
import csv
import json

import torch
from Teacher import ROOT, DATA, Split, ContactTeacher, manifest, digest, fit, stats, infer, SEED


def physical_prior(data):
    """No fitting and no history. The same clipped observations as the networks."""
    x = data.x.double()
    m,delta = x[...,2]*13e-6,x[...,3]*20e-6
    kn,kt = x[...,6]*300,x[...,7]*300
    cn,ct = .5*x[...,8]*torch.sqrt(kn*m),.5*x[...,9]*torch.sqrt(kt*m)
    n = (kn*delta+cn*x[...,4]).clamp_min(0)
    t = -torch.minimum(ct*x[...,5],x[...,10]*n)
    return stats(torch.stack([n,t],-1)/.032,data.y)

def range_check(data):
    # Endpoints are observable from input alone. This post-fit diagnostic never
    # excludes an episode from the principal scores or the distillation set.
    net=ContactTeacher()
    net.load_state_dict(torch.load(ROOT/'weights.pt',weights_only=True,map_location='cpu')['weights'])
    pred=infer(net.eval(),data.x)
    mask=(data.x[...,3]>=2.2)|(data.x[...,4].abs()>=1)|(data.x[...,5]>=1)
    return dict(at_limit=stats(pred[mask],data.y[mask]),within_range=stats(pred[~mask],data.y[~mask]),
                episodes=[dict(folder=data.keys[i*64][0],pair=data.keys[i*64][1])
                          for i in torch.where(mask.any(1))[0].tolist()])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--teacher-fraction', type=float, default=.30)
    parser.add_argument('--epochs', type=int, default=16)
    args = parser.parse_args()
    fraction = args.teacher_fraction
    assert 0 < fraction <= 1
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    cases = manifest(DATA)
    tr, val = (Split(DATA,cases,k) for k in ['train','valid'])
    path = ROOT/'predictions.csv'
    teacher = json.loads((ROOT/'metrics.json').read_text())
    assert teacher['sha256']['predictions.csv']==digest(path)
    assert teacher['train']['contacts']==tr.sources and teacher['valid']['contacts']==val.sources
    soft = []
    with path.open(newline='',encoding='utf-8') as f:
        reader=csv.reader(f)
        assert next(reader)==['folder','pair','step','fn','ft']
        for row,key in zip(reader,tr.keys,strict=True):
            assert tuple(row[:3])==key
            soft.append([float(row[3]),float(row[4])])
    labels = {'hard':tr.y, 'blend':torch.lerp(tr.y,torch.tensor(soft).view_as(tr.y),fraction)}
    outputs = []
    for index,seed in enumerate((SEED+7,SEED+17,SEED+37)):
        for method in (('blend','hard') if index%2 else ('hard','blend')):
            print('Fixed GRU',seed,method,flush=True)
            net,log = fit(tr,val,labels[method],args.epochs,width=8,layers=1,seed=seed)
            outputs.append((net,dict(seed=seed,method=method,parameters=log['parameters'],
                                     validation=min(log['validation']),epoch=log['best_epoch'])))
    test=Split(DATA,cases,'test')
    assert teacher['test']['contacts']==test.sources
    for net,row in outputs:
        row['test']=stats(infer(net,test.x),test.y)
        print(row)
    prior=physical_prior(test)
    print('Memoryless physical prior',prior)
    report=dict(teacher_fraction=fraction,epochs=args.epochs,teacher_sha256=digest(path),physical_prior=prior,
                teacher_range_check=range_check(test),
                pairs=[row for _,row in outputs])
    (ROOT/'ablation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
