"""Compare each trajectory to the matching published row and the matched control."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from compare import comparison
from records import check_sizes


def appendix(raw, dim):
    prefix = 'A1.T' + str(dim + 1)
    table = raw.split('<figure id="' + prefix + '"', 1)[1].split('</figure>', 1)[0]
    rows = []
    for tr in re.findall(r'<tr\b.*?</tr>', table, flags=re.S):
        cells = [re.sub('<[^>]*>', '', c).strip().replace(',', '')
                 for c in re.findall(r'<td\b[^>]*>(.*?)</td>', tr, flags=re.S)]
        if cells and cells[0].isdigit():
            if len(cells)!=6 or int(cells[0])!=len(rows)+1:
                raise ValueError('Unexpected TRACE appendix format')
            rows.append(list(map(float, cells)))
    check_sizes(dim, [int(r[1]) for r in rows])
    cols = ['short_avg','roll_avg','final','deposit'] if dim==2 else ['roll_avg','final']
    return {key: np.array([r[i+2]/100 for r in rows]) for i,key in enumerate(cols)}


def effects(x, y, idx, rounding=0):
    # Percent change in the mean, not the mean of per-case ratios.
    sample = 100*(1-x[idx].mean(1)/y[idx].mean(1))
    return dict(reduction_pct=float(100*(1-x.mean()/y.mean())),
                interval95_pct=np.quantile(sample,[.025,.975]).tolist(),
                improved=int((x<y-rounding).sum()),
                improved_at_least_30pct=int((x<=.7*(y-rounding)).sum()),
                rounding_ties=int((np.abs(x-y)<=rounding).sum()))


def read(run):
    report=comparison(run)
    with (run/'trajectories.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    return {key:np.array([float(r[key]) for r in rows])
            for key in report['metrics'] if key!='ke_peak_ratio'}


def paired(root, html, names):
    raw=html.read_bytes()
    out=dict(source='https://arxiv.org/html/2609.02991v2#A1',article_sha256=hashlib.sha256(raw).hexdigest(),
             note='20,000 paired bootstrap resamples of whole test scenes. Conditional on frozen models. '
                  'Printed rows have a half-unit rounding margin in win counts. '
                  'Reduction uses the mean of rounded rows, which may differ from the printed mean.',
             seed_by_dim={'2':83249, '3':83250}, results={})
    for dim in (2,3):
        ref=appendix(raw.decode('utf8'),dim)
        n=len(ref['roll_avg'])
        idx=np.random.default_rng(out['seed_by_dim'][str(dim)]).integers(0,n,(20000,n))
        for stem,control in names:
            for suffix in (['2','2-short'] if dim==2 else ['3']):
                path=stem+'-'+suffix
                model=read(root/path)
                plain=read(root/(control+'-'+suffix))
                out['results'][path]={key:dict(scenes=n,against_TRACE=effects(vec,ref[key],idx,.00005),
                                               against_control=effects(vec,plain[key],idx))
                                      for key,vec in model.items()}
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--article',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--particles-only',action='store_true')
    args=p.parse_args()
    names=[('Paper','Control')]
    if not args.particles_only:
        names.append(('Continuum','ContinuumControl'))
    result=paired(args.root,args.article,names)
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf8')
