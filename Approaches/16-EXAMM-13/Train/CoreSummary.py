"""Archive the matched runs and cross proposal widths without retraining the network."""
import csv, argparse, json, ctypes as ct
from pathlib import Path
import numpy as np
import torch as t
from Core import here, v12, Motion, Bank, score, width
from CoreTransfer import Transport, replay

def merge(output,sources):
    rows=[]
    for path in sources:
        with path.open() as f:
            rows.extend(csv.DictReader(f))
    with (here/output).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def main(args):
    t.set_num_threads(3)
    t.set_num_interop_threads(1)
    sources=[args.out,args.out/'seed1302',args.out/'seed1303']
    merge('CoreScores.csv',[s/'scores.csv' for s in sources])
    merge('CoreTransfer.csv',[args.out/'transfer.csv'])
    dll=ct.CDLL(str((args.legacy/'Evolution/Window.dll').resolve()))
    current=Transport(args.data,'valid',dll)
    legacy=Bank(args.legacy,'valid')
    ids=t.randperm(len(legacy.rows),generator=t.Generator().manual_seed(1300))[:4096]
    val=[legacy.sample(batch) for batch in ids.split(256)]
    models={'Frozen12':Motion(v12/'motion.json')}
    for name in ('EndpointLearned','EndpointTransport'):
        models[name]=Motion(args.out/name/'motion.json')
    widths={'fixed':width,'learned':models['EndpointLearned'].graph['bed_width_mm'],
            'transport':models['EndpointTransport'].graph['bed_width_mm'],'free':None}
    with (here/'CoreHeads.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['weights','width','width_mm','legacy_mean_step_mm','legacy_lift_step_mm','legacy_lift_bias_y_mm',
                         'approach_step_mm','after_step_mm','approach_depth_mm','after_depth_mm'])
        work=args.out/'cross.csv'
        for name,net in models.items():
            for head,w in widths.items():
                legacy_values=score(net,val,w)
                with work.open('w',newline='') as scratch:
                    replay(name,net,w,current,csv.writer(scratch))
                with work.open() as scratch:
                    rows=list(csv.reader(scratch))
                assert len(rows)==128 and rows[0][6]=='approach' and rows[1][6]=='after'
                values=np.asarray([r[7:] for r in rows],float).reshape(64,2,-1).mean(0)
                writer.writerow([name,head,w,legacy_values[1],legacy_values[8],legacy_values[9],*values[:,0],*values[:,4]])

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('legacy',type=Path)
    p.add_argument('data',type=Path)
    p.add_argument('out',type=Path)
    main(p.parse_args())
