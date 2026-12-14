"""Verify paused checkpoints, train-only cohort splits and matched summary."""
from pathlib import Path
from statistics import fmean
import argparse
import csv
import json
import math
from Check import cases
from Pilot import SEEDS, VALID


def report(root):
    def load(rel):
        return json.loads((root/rel).read_text())
    def subset(name):
        with (root/name/'Subset.csv').open(newline='') as f:
            return {(int(x['dim']),int(x['scene'])):x for x in csv.DictReader(f)}
    original, check = subset('Round1'), subset('Confirmed')
    assert len(original)==len(check)==12 and set(original)==set(check)
    combined=[]
    for d in (2,3):
        plans=['Round1','Planar'] if d==2 else ['Round1']
        for folder in plans:
            hist=load(f'{folder}/D{d}.json')['history']
            assert len(hist)==5
            for r in hist:
                assert len(set(r['screen']+r['confirm']))==10 and len(r['first'])==7
                pick=str(r['chosen'])
                assert r['pooled'][pick]['loss']<=r['pooled']['0']['loss']
                assert r['second'][pick]['loss']<=r['second']['0']['loss']
        selected=load(f'Confirmed/D{d}.json')
        # These archived runs selected the same weights twice. If a later run
        # selects a different model, its two subsets must be reported separately.
        if selected['genome']!=load(f'Round1/D{d}.json')['genome']:
            raise ValueError('Different checkpoints across subset runs, cannot pool')
        assert selected['genome'][33:]==SEEDS[str(d)]['best']['genome'][33:]
        for name,measures in selected['repeats'].items():
            assert all(x['outside']==0 for x in measures)
            reconstructed=fmean(fmean(scene) for scene in selected['scene_rmse'][name])
            assert math.isclose(reconstructed,selected['means'][name]['rmse'])
            assert all(len(case)==VALID[d] for case in selected['scene_rmse'][name])
        ids,old,ref=cases(d)
        for i in ids:
            a,b=original[d,i],check[d,i]
            assert a['particles']==b['particles']==old[i]['particles']==ref[i]['particles']
            assert float(a['trace_appendix'])==float(b['trace_appendix'])==float(ref[i]['appendix'])
            assert float(a['examm13'])==float(b['examm13'])==float(old[i]['rmse_with_seed'])
            assert float(a['outside'])==float(b['outside'])==0
            row=dict(dim=d,scene=i,particles=a['particles'])
            for key in ['examm13','trace_appendix','paused','pilot','overlap_paused','overlap_pilot']:
                row[key]=fmean([float(a[key]),float(b[key])])
            combined.append(row)
        group=[r for r in combined if r['dim']==d]
        print(d, {k:round(fmean(r[k] for r in group),6) for k in ('examm13','trace_appendix','paused','pilot')},
              'paired wins', {k:sum(r['pilot']<r[k] for r in group) for k in ('examm13','trace_appendix','paused')})
    with (root/'Matched.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=combined[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(combined)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root',type=Path)
    report(cli.parse_args().root)
