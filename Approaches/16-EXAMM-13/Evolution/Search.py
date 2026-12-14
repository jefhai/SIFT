"""Run three independent transport-weighted EXACT searches."""
import argparse,json,sys
from pathlib import Path
import numpy as np
here=Path(__file__).resolve().parent
old=here.parents[1]/'13-EXAMM-10'
sys.path.insert(0,str(old/'Evolution'))
import Train
from Samples import auxiliary,transmission,digest

def stratify(samples,split,n):
    src=samples/(split+'.bin')
    data=np.memmap(src,mode='r',dtype='<f4').reshape(-1,32,47)
    counts=[]
    for i in range(0,len(data),4096):
        r=data[i:i+4096]
        rising=(r[:,:,39]>.05)&(r[:,:,36]>.25)&(r[:,:,13]<.5)
        counts.append(np.stack((rising.sum(1),transmission(r).sum(1)),1))
    labels=np.concatenate(counts)
    rng=np.random.default_rng(130471 if split=='train' else 130517)
    pool=np.ones(len(labels),bool)
    picked=[]
    for k,quota in [(0,n//2),(1,n//6),(-1,n//3)]:
        keep=pool if k<0 else pool&(labels[:,k]>0)
        chosen=rng.permutation(np.flatnonzero(keep))[:quota]
        assert len(chosen)==quota
        pool[chosen]=False
        picked.extend(chosen.tolist())
    ids=rng.permutation(picked)
    block=data[ids]
    if split=='valid':
        block.tofile(args.output/'valid.full')
        ref=json.loads((here.parents[1]/'15-EXAMM-12/Train/motion.json').read_text())
        with (args.output/'decoder.bin').open('wb') as out:
            for layer in ref['decoder']:
                for key in ('w','b'):np.array(layer[key],dtype='<f8').tofile(out)
            np.array(ref['drift'],dtype='<f8').tofile(out)
    mask=transmission(block).astype(np.uint8)
    return auxiliary(block),mask,dict(total=len(data),available_events=int(labels[:,1].sum()),
        selected_events=int(mask.sum()),rising_steps=int(labels[ids,0].sum()),indices=ids.tolist(),sha256=digest(src))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path)
    p.add_argument('dem',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--seeds',nargs='+',type=int,default=[13007,13033,13063])
    p.add_argument('--budget',type=int,default=192)
    p.add_argument('--iterations',type=int,default=4)
    p.add_argument('--train',type=int,default=108)
    p.add_argument('--valid',type=int,default=84)
    p.add_argument('--workers',type=int,default=3)
    args=p.parse_args()
    args.arm='DEM'
    Train.material=stratify
    Train.run(args)
    winners=args.output/'Winners'
    g=json.loads((winners/'winner.json').read_text())
    ref=json.loads((here.parents[1]/'15-EXAMM-12/Train/motion.json').read_text())
    g.update({key:ref[key] for key in ('drift','decoder')})
    (winners/'motion.json').write_text(json.dumps(g,indent=1)+'\n')
