"""Check paired Sand results and compare the current export to EXAMM - 8."""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np
BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(BASE / '09-EXAMM-6' / 'Paper'))
from compare import comparison

def load(root,tag):
    directory=root/('Frozen-'+tag)
    meta=comparison(directory)
    with (directory/'trajectories.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    return meta,{key:np.array([float(r[key]) for r in rows]) for key in rows[0]}

def compare(root):
    prior=BASE/'11-EXAMM-8/Paper/Constraints'
    rng=np.random.default_rng(9367)
    results={}
    provenance=json.loads((root/'Provenance.json').read_text())
    for tag in ('2','2-short','3'):
        current,x=load(root,tag)
        old,y=load(prior,tag)
        if (current['test_sha256']!=old['test_sha256'] or current['protocol']!=old['protocol']
                or current['exe_sha256']!=provenance['exe_sha256']):
            raise ValueError(f'Mismatched source or executable for {tag}')
        for key in ['trajectory','particles']+[k for k in x if k.startswith('reference_')]:
            if not np.array_equal(x[key],y[key]):raise ValueError(f'Unmatched cases {tag} {key}')
        n=len(x['particles'])
        picks=rng.integers(0,n,(10000,n))
        report={}
        for key,m in current['metrics'].items():
            a=x[key];b=y[key]
            if key=='ke_peak_ratio':
                report[key]=dict(median=float(np.median(a)),prior_median=float(np.median(b)),
                                 closer_to_one=int((abs(a-1)<abs(b-1)).sum()))
                continue
            changes=100*(1-a[picks].mean(1)/b[picks].mean(1))
            limits=np.quantile(changes,[.025,.975]).tolist()
            report[key]=dict(mean=float(a.mean()),prior_mean=float(b.mean()),reduction_pct=float(100*(1-a.mean()/b.mean())),
                             lower=int((a<b).sum()),cases=n,paired_interval_pct=limits)
        if tag!='2-short':
            for key in ('particles','prediction_ever_outside','prediction_end_outside','prediction_final_static_ids'):
                report[key]=dict(total=int(x[key].sum()),prior_total=int(y[key].sum()))
        results[tag]=report
    (root/'Paired.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
    print(json.dumps(results,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    compare(parser.parse_args().run)
