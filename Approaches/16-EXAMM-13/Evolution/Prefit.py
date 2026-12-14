"""Identical transport batches for the selected EXACT core, locked topology and GRU controls."""
from pathlib import Path
import argparse,sys,csv,json,math,time
import torch as t
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'Train'))
from Core import Motion,Bank,criterion,score,emit_arm,v12,fields

class GRUControl(Motion):
    def __init__(self):
        super().__init__(v12/'motion.json')
        self.gru=t.nn.GRU(20,4,batch_first=True)
        self.project=t.nn.Linear(4,8)
        self.w.requires_grad_(False)
    def core(self,x,reset=False,active=None,prev=None):
        u=t.tanh(x+self.bias[self.inputs])
        if reset:
            z,h=self.gru(u.reshape(-1,1,20))
            z=z.reshape(*u.shape[:2],4)
        else:z,h=self.gru(u)
        return u,t.tanh(self.project(z)),h

def run(args):
    t.set_num_threads(3)
    t.set_num_interop_threads(1)
    args.output.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    bank=Bank(args.data,'train')
    validation=Bank(args.data,'valid')
    ids=t.randperm(len(validation.rows),generator=t.Generator().manual_seed(1300))[:4096]
    held=[validation.sample(idx) for idx in ids.split(256)]
    rising=[]
    for i,batch in enumerate(bank.rows.split(4096)):
        mask=((batch[:,:,39]>.05)&(batch[:,:,36]>.25)&(batch[:,:,13]<.5)).any(1)
        rising.append(t.nonzero(mask).flatten()+4096*i)
    pool=t.cat(rising)
    print('rising pool',len(pool),flush=True)
    def evaluate(net,arm,n,reset=False):
        stats=score(net,held,args.width,reset)
        w.writerow([args.seed,arm,n,args.width,*stats]);f.flush()
        print(arm,n,'loss, mean, carry',*(round(stats[i],6) for i in (0,1,8)),round(time.monotonic()-start,1),flush=True)
        return stats[0]+.35*stats[8]+.10*abs(stats[9])
    with (args.output/'training.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(fields)
        for arm in ('EXACT','Fixed12','GRU','Reset'):
            t.manual_seed(args.seed)
            net=GRUControl() if arm=='GRU' else Motion(v12/'motion.json' if arm=='Fixed12' else args.initial)
            net.drift.requires_grad_(False)
            groups=[dict(params=[net.bias,net.w],lr=.003),dict(params=net.head.parameters(),lr=.0018)]
            if arm=='GRU':groups+=[dict(params=[*net.gru.parameters(),*net.project.parameters()],lr=.003)]
            opt=t.optim.AdamW(groups,weight_decay=.0001)
            scheduler=t.optim.lr_scheduler.CosineAnnealingLR(opt,args.updates,eta_min=.00025)
            t.manual_seed(args.seed)
            reset=arm=='Reset'
            evaluate(net,arm,0,reset)
            best=math.inf
            for n in range(1,args.updates+1):
                idx=t.cat((pool[t.randint(len(pool),(128,))],t.randint(len(bank.rows),(256,))))
                loss=criterion(net,bank.sample(idx),True,True,args.width,reset)
                opt.zero_grad(set_to_none=True)
                loss.backward();t.nn.utils.clip_grad_norm_(net.parameters(),1.5)
                opt.step();scheduler.step()
                if n%80 and n!=args.updates:continue
                value=evaluate(net,arm,n,reset)
                if value>=best:continue
                best=value
                if arm in ['GRU','Reset']:
                    t.save(net.state_dict(),args.output/(arm+'.pth'))
                    continue
                out=args.output if arm=='EXACT' else args.output/'Fixed12'
                emit_arm(out,net,arm,n,args.seed,args.width)
                g=json.loads((out/'motion.json').read_text())
                if arm=='EXACT':
                    g['refit']['source']='EXAMM-13/Evolution/motion.json' if args.initial==here/'motion.json' else args.initial.name
                    for k in ('reset_mse','valid_mse'):g.pop(k,None)
                (out/'motion.json').write_text(json.dumps(g,indent=1)+'\n')
                (out/'Motion.hlsl').write_text((out/'Motion.hlsl').read_text().replace('Train/Core.py','Evolution/Prefit.py'))
                assert max((a-b).abs().max().item() for a,b in zip(net.parameters(),Motion(out/'motion.json').parameters()))<1.e-6
            print('Best',arm,best,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--initial',type=Path,default=here/'motion.json')
    p.add_argument('--width',type=float,default=1.)
    p.add_argument('--seed',type=int,default=13103)
    p.add_argument('--updates',type=int,default=480)
    run(p.parse_args())
