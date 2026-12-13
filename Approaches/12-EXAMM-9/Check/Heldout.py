"""Scene-level diagnostics, never treating neighbouring grains as independent samples."""
import csv
from pathlib import Path
import numpy as np
folder=Path(__file__).resolve().parents[1]/'Results'
with (folder/'test.csv').open() as f:
    rows=list(csv.DictReader(f))
names=['EXAMM8','EXAMM9','NoHistory','NoExchange']
cases=sorted({r['folder'] for r in rows})
families=sorted({case.split('-')[1] for case in cases})
assert len(cases)==100 and len(families)==10
metrics=list(rows[0])[3:]
groups={(r['model'],r['folder'],int(r['step'])): [float(r[m]) for m in metrics] for r in rows}
assert len(groups)==len(rows)==2000
rng=np.random.default_rng(905)
with (folder/'paired.csv').open('w',newline='') as out:
    log=csv.writer(out)
    log.writerow(['family','step','model']+metrics+['position_change_vs_8_mm','low95_mm','high95_mm','improved_cases','total_cases'])
    for family in ['All']+families:
        ids=[case for case in cases if family=='All' or case.split('-')[1]==family]
        for k in [1,8,32,64,95]:
            base=np.array([groups['EXAMM8',case,k] for case in ids])
            draws=rng.integers(len(ids),size=(10000,len(ids)))
            for name in names:
                data=np.array([groups[name,case,k] for case in ids])
                delta=(data-base)[:,0]
                ci=np.percentile(delta[draws].mean(1),[2.5,97.5])
                log.writerow([family,k,name,*data.mean(0),delta.mean(),*ci,(delta<0).sum(),len(ids)])
