"""Repeat on the same validation inputs. GPU neighbour reductions vary between launches."""
from pathlib import Path
from statistics import fmean
import json
import argparse
from Pilot import GPU, SEEDS, VALID, summary, dump


def confirm(bins,data,first,planar,out):
    out.mkdir(parents=True,exist_ok=False)
    for d in (2,3):
        weights={'paused':SEEDS[str(d)]['best']['genome'],
                 'pilot':json.loads((first/f'D{d}.json').read_text())['genome']}
        if d==2:
            weights['planar']=json.loads((planar/'D2.json').read_text())['genome']
        keys=list(weights)
        measurements={name:[] for name in keys}
        per_case={name:[] for name in keys}
        for shift in range(len(keys)):
            for name in keys[shift:]+keys[:shift]:
                gpu=GPU(bins/('Original' if name=='paused' else 'Pilot'),data,d)
                try:
                    rows=[gpu.run('valid',i,300,weights[name],1) for i in range(1,VALID[d]+1)]
                finally:
                    gpu.finish()
                measurements[name].append(summary(rows))
                per_case[name].append([r['rmse'] for r in rows])
        averages={k:{metric:fmean(x[metric] for x in seq) for metric in seq[0]}
                  for k,seq in measurements.items()}
        # Preserve the archived model unless both accuracy and combined loss improve.
        base=averages['paused']
        eligible=[k for k,m in averages.items() if m['loss']<=base['loss'] and
                  m['rmse']<=base['rmse'] and m['outside']<=base['outside']]
        best=min(eligible,key=lambda k:averages[k]['rmse'])
        dump(out/f'D{d}.json',dict(dim=d,selected=best,genome=weights[best],
             means=averages,repeats=measurements,scene_rmse=per_case))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('bins','data','first','planar','out'):
        p.add_argument(name,type=Path)
    confirm(**vars(p.parse_args()))
