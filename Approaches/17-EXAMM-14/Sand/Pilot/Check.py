"""Small, fixed, particle-count stratified check after freezing both candidates."""
import argparse
import csv
import json
from pathlib import Path
from Pilot import GPU, HERE, SEEDS, summary, dump

APPROACHES=HERE.parents[2]


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def cases(d):
    archive=read(APPROACHES/'16-EXAMM-13/Table5/Results/scenes.csv')
    old={int(r['scene']):r for r in archive if r['model']=='EXAMM13' and int(r['dim'])==d}
    n=len(old)
    assert n=={2:30,3:100}[d]
    # Select midpoints of six equal-frequency bands, before reading errors.
    order=sorted(old,key=lambda i:(int(old[i]['particles']),i))
    ids=[order[((2*q+1)*n)//12] for q in range(6)]
    refs=read(APPROACHES/'14-EXAMM-11/Authors/Results/appendix.csv')
    trace={int(r['scene']):r for r in refs if int(r['dim'])==d}
    return ids,old,trace


def run(bins,data,test,results):
    rows=[]
    for d in (2,3):
        ids,old,trace=cases(d)
        winner=json.loads((results/f'D{d}.json').read_text())['genome']
        seed=SEEDS[str(d)]['best']['genome']
        forecasts={}
        for name,shader,w in [('paused','Original',seed),('pilot','Pilot',winner)]:
            g=GPU(bins/shader,data,d,test)
            try:
                forecasts[name]=[g.run('test',i,300,w,1) for i in ids]
            finally:
                g.finish()
        for i,base,trial in zip(ids,forecasts['paused'],forecasts['pilot']):
            n=int(old[i]['particles'])
            assert n==int(trace[i]['particles'])==int(base['particles'])==int(trial['particles'])
            assert all(abs(r['future']*300-r['rmse']*301)<1.e-6 for r in (base,trial))
            rows.append(dict(dim=d,scene=i,particles=n,examm13=float(old[i]['rmse_with_seed']),
                             trace_appendix=float(trace[i]['appendix']),paused=base['rmse'],pilot=trial['rmse'],
                             overlap_paused=base['overlap'],overlap_pilot=trial['overlap'],
                             energy_paused=base['energy_error'],energy_pilot=trial['energy_error'],
                             outside=trial['outside'],gpu_ms_paused=base['gpu_ms'],gpu_ms_pilot=trial['gpu_ms']))
    with (results/'Subset.csv').open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('bins','data','test','results'):
        cli.add_argument(name,type=Path)
    run(**vars(cli.parse_args()))
