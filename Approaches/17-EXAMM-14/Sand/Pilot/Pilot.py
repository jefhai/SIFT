"""Five bounded rounds of paired screening per dimension. No long-run state or tests."""
import argparse
from pathlib import Path
import json
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from Fit import GPU, TRAIN, VALID, metrics

SEEDS = json.loads((HERE/'Seeds.json').read_text())['models']


def dump(path,obj):
    path.write_text(json.dumps(obj,allow_nan=False,indent=2)+'\n',encoding='utf8',newline='\n')


def summary(rows):
    m = metrics(rows)
    # Keep the original quality terms. Same layer count for every proposal.
    # Eliminate dispatch timing noise while ranking. Measure cost separately.
    quality = (m['rmse']+.12*m['final']+.14*m['energy_error']+.07*m['overlap']
               +.16*m['escaped']+.035*min(1,m['tail_ratio'])+.13*max(0,m['overlap']-.01))
    if not np.isfinite(quality):
        raise ValueError("Non-finite candidate")
    return {k:m[k] for k in ('rmse','final','energy_error','overlap','outside','gpu_ms')} | dict(loss=quality)


def propose(parent, d, step):
    rng = np.random.default_rng([14127,d,step])
    p = np.array(parent,dtype=float)
    trials = [parent]
    # Six challengers around the same incumbent. Slot 32 mixes in the new
    # observation. The transfer radius and three decoder gains may leave their
    # earlier saturated bounds. All changes remain model parameters.
    for j in range(3):
        delta = np.zeros_like(p)
        if j==0:
            if step==0:
                for mix in (.5,1.):
                    trials.append(parent[:32]+[mix]+parent[33:])
                continue
            delta[32]=rng.uniform(.15,.6)
            delta[[14,30,31]]=rng.normal(size=3)*[.075,.065,.12]
        elif j==1:
            delta[3]=(.045,.022,.06,.015,.027)[step]
            if step:
                delta[[4,13,15,29]]=rng.normal(size=4)*[.027,.07,.012,.09]
        else:
            delta[[5,6,7,9,10,11,12,16]]=rng.normal(size=8)*[.04,.052,.018,.035,.02,.025,.05,.025]
            # Change the recurrent path, including both delayed connections.
            delta[33:]=rng.normal(0,.05,252)*(rng.random(252)<.11)
            delta[-2:]=rng.normal(0,.1,2)
        for sign in (1,-1):
            x=p+sign*delta
            for i,lo,hi in [(3,.94,1.23),(4,.09,.54 if d==2 else .36),(7,.04,.82),
                            (9,.08,.76),(10,.76,1.13),(11,.015,.76),(12,.6,2.1),
                            (13,.4,1.48),(14,-.45,.45),(15,-.04,.18),(16,-.08,.45),
                            (29,-.25,1.4),(30,-.5,.5),(31,-.8,.8),(32,0,1)]:
                x[i]=np.clip(x[i],lo,hi)
            trials.append([int(p[0])]+x[1:].tolist())
    return trials


def paired(gpu, d, parent, step, proposer=propose):
    # Disjoint within each round. Shuffle each size band independently.
    rng=np.random.default_rng([14128,d,step])
    ids=sorted(range(1,TRAIN[d]+1),key=lambda i:(gpu.data/'train'/f'D{d}-{i}.bin').stat().st_size)
    bands=np.array_split(ids,4)
    for a in bands:
        rng.shuffle(a)
    screen=[int(a[0]) for a in bands]
    confirm=[int(a[1]) for a in bands]+[int(bands[k][2]) for k in (step%4,(step+2)%4)]
    assert len(set(screen+confirm))==10
    trials=proposer(parent,d,step)
    rankings = {}
    for scene in screen:
        for j in rng.permutation(len(trials)):
            rankings.setdefault(int(j),[]).append(gpu.run('train',scene,300,trials[j],30))
    pre=[summary(rankings[i])['loss'] for i in range(len(trials))]
    finalists=[0]+sorted(range(1,len(trials)),key=lambda i:pre[i])[:2]
    for scene in confirm:
        for j in rng.permutation(finalists):
            rankings[j].append(gpu.run('train',scene,300,trials[j],30))
    full = {j:summary(rankings[j]) for j in finalists}
    second = {j:summary(rankings[j][len(screen):]) for j in finalists}
    # Require improvement on fresh confirmation data and pooled scenes.
    eligible=[j for j in finalists if full[j]['outside']<=full[0]['outside']
              and second[j]['loss']<=second[0]['loss'] and full[j]['rmse']<=full[0]['rmse']]
    picked=min(eligible,key=lambda j:full[j]['loss'])
    return trials[picked], dict(round=step+1,screen=screen,confirm=confirm,
                               first=pre,pooled=full,second=second,chosen=picked)


def fit(bin_dir,data,d,folder):
    initial=SEEDS[str(d)]['best']['genome']
    assert len(initial)==285 and initial[32]==0
    gpu=GPU(bin_dir/'Pilot',data,d)
    gpu.data=data
    try:
        parent=initial
        history=[]
        for step in range(5):
            parent,record=paired(gpu,d,parent,step)
            history.append(record)
        dump(folder/f'D{d}.json',dict(dim=d,gpu=gpu.adapter,history=history,genome=parent))
    finally:
        gpu.finish()


def validate(bin_dir,data,d,folder):
    seed=SEEDS[str(d)]['best']['genome']
    model=json.loads((folder/f'D{d}.json').read_text())['genome']
    out={}
    for label,engine,w in [('paused','Original',seed),('port','Pilot',seed),
                            ('without_feature','Pilot',model[:32]+[0]+model[33:]),
                            ('candidate','Pilot',model)]:
        gpu=GPU(bin_dir/engine,data,d)
        try:
            rows=[gpu.run('valid',i,300,w,1) for i in range(1,VALID[d]+1)]
            out[label]=dict(mean=summary(rows),scenes=rows)
        finally:
            gpu.finish()
    dump(folder/f'Valid{d}.json',out)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('bin','data','out'):
        cli.add_argument(name,type=Path)
    a=cli.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    for d in (2,3):
        fit(a.bin,a.data,d,a.out)
    for d in (2,3):
        validate(a.bin,a.data,d,a.out)
    print('Completed 460 training trajectories and 72 paired validation forecasts.')
