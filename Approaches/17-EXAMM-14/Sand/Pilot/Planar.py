"""A short 2D-only follow-up with coordinated contact and recurrent perturbations."""
import argparse
from pathlib import Path
import json
import numpy as np

from Pilot import GPU, dump, paired, validate


def planar(parent,d,step):
    assert d==2
    if step==5:
        trials=[parent]
        for r in (1.19,1.23,1.27,1.31,1.35,1.39):
            model=parent.copy()
            model[3]=r
            trials.append(model)
        return trials
    rng=np.random.default_rng([14044,d,step])
    trials=[parent]
    for mode in range(3):
        delta=np.zeros(285)
        if mode==0:
            # Couple range and contact gain to explore smoother dense packing.
            delta[3]=(.05,.022,.035,.015)[step-6]
            delta[4]=-delta[3]*rng.uniform(.25,.9)
            delta[29]=rng.normal(0,.21)
        elif mode==1:
            # Allow the recurrent outputs to jointly gate transfer and pressure.
            delta[[14,17,20,23,27,28,30,31]]=rng.normal(size=8)*[.08,.12,.10,.12,.14,.06,.12,.12]
            delta[-2:]=rng.normal(0,.12,2)
            delta[32]=.22
        else:
            # Learn tangential and normal response independently at fixed range.
            delta[[5,6,7,8,9,11,12,13,15,16]]=rng.normal(size=10)*[.1,.15,.025,.18,.05,.085,.12,.10,.04,.08]
        for sign in (1,-1):
            x=np.array(parent)+sign*delta
            for i,low,high in ((3,.965,1.42),(4,.18,.55),(7,.04,.52),(8,1.15,1.84),
                               (9,.17,.77),(11,.02,.75),(12,.38,1.9),(13,.58,1.54),
                               (14,-.48,.48),(15,-.025,.22),(29,-.4,1.4),(30,-.7,.7),
                               (31,-.85,.8),(32,0,1)):
                x[i]=np.clip(x[i],low,high)
            trials.append([int(x[0])]+x[1:].tolist())
    return trials


def run(bins,data,initial,out):
    out.mkdir(parents=True,exist_ok=False)
    parent=json.loads((initial/'D2.json').read_text())['genome']
    gpu=GPU(bins/'Pilot',data,2)
    gpu.data=data
    history=[]
    try:
        for step in range(5,10):
            parent,record=paired(gpu,2,parent,step,planar)
            history.append(record)
        dump(out/'D2.json',dict(dim=2,gpu=gpu.adapter,history=history,genome=parent))
    finally:
        gpu.finish()
    validate(bins,data,2,out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('bins','data','initial','out'):
        p.add_argument(name,type=Path)
    run(**vars(p.parse_args()))
