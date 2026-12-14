"""Summarize disjoint native readbacks with the exact phase of each solver."""
import sys, csv
from pathlib import Path
from Detail import detail
from Analyze import save
runs=Path(sys.argv[1])
rows=[]
for p in sorted(runs.glob('*.csv')):
    frames=detail(p)
    for a in frames:
        for k in ('deep10_g','deep25_g','deep50_g'):
            a[k[:-2]+'_pct']=100*a[k]/a['aligned_g']
    rows.extend(frames)
    print(p.stem)
    for f in frames:
        if round(f['ms']) in (-100,0,33,100,400):
            print('%4i'%round(f['ms']),*(f"{f[k]:.3f}" for k in ('aligned_g','deep10_pct','deep50_pct','p95_mm','deck_band_g')))
save(runs.parent/'profile.csv',rows)
