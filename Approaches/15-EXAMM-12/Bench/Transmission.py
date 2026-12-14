"""Aggregate matched pulse traces, or redraw the archived CSV. Python 3.10+, NumPy."""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import xml.etree.ElementTree as ET
from html import escape

import numpy as np

HERE = Path(__file__).resolve().parents[3]/'Documentation/Media/Solvers12'
NAMES = {'Grain': 'Grain GPU', 'TRACE': 'Compact TRACE', 'EXAMM10': 'EXAMM - 10', 'EXAMM11': 'EXAMM - 11', 'EXAMM12': 'EXAMM - 12'}
COLORS = {'Grain': '#265E9E', 'TRACE': '#B74E13', 'EXAMM10': '#77349B', 'EXAMM11': '#A12C43', 'EXAMM12': '#00716A'}
BED = '9e957dafd4b8af673499b3054575f476cf9387c7a15002afefb01ad182d488ad'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def save(path, rows):
    with path.open('w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def aggregate(base, new):
    folders = dict(Grain=(base, '02-Grain'), TRACE=(base, '05-TRACE'))
    folders['EXAMM10'] = (base, '13-EXAMM-10')
    folders['EXAMM11'] = (base, '14-EXAMM-11')
    folders['EXAMM12'] = (new or base, '15-EXAMM-12')
    archive, inputs = [], []
    # A stricter comparison can fix IDs across both aperture widths too.
    shared = np.full(16637,8.,dtype=float)
    seed = None
    for slots in (12,21):
        for model,(path,_) in folders.items():
            a = np.memmap(path / f'{model}-{slots}.bin',mode='r',dtype='<f8',shape=(16637,36))
            if seed is None:
                seed = a[:, :5].copy()
            require(np.array_equal(seed,a[:, :5]), 'Slat variants have different initial IDs')
            shared = np.minimum(shared,a[:, 5])
    for slats in [12, 21]:
        traces = {}
        for model, (path, folder) in folders.items():
            raw = path / f'{model}-{slats}.bin'
            bed = path / folder / 'Bed.bin'
            require(sha(bed) == BED, f'Unexpected prepared bed in {folder}')
            data = np.fromfile(raw, '<f8').reshape(16637, 36)
            require(np.isfinite(data).all() and np.all(np.diff(data[:, 0]) > 0), 'Bad trace')
            require(np.all(data[:, 5:7] == np.floor(data[:, 5:7])) and np.all(data[:, 5] <= 8)
                    and np.all(data[:, 5:7] >= -1), 'Bad history')
            require(np.all(data[:, 9::9] == 0), 'Nonzero initial displacement')
            inputs.append(dict(model=model, slats=slats, file=raw.name, sha256=sha(raw), bed_sha256=BED))
            traces[model] = data
        ref = traces['Grain']
        for trace in traces.values():
            require(np.array_equal(trace[:, [0,1,2,3,4,6,7]], ref[:, [0,1,2,3,4,6,7]]),
                    'Seed IDs, coordinates, mass or initial graph differ')
        common = np.minimum.reduce([a[:, 5] for a in traces.values()])
        valid = common >= 4
        y, x, distance = ref[:, 2], ref[:, 1], ref[:, 6]
        groups = {
            'fixed': np.ones(len(ref), bool),
            'common100': valid, 'common200': common >= 8,
            'both100': shared >= 4, 'both200': shared >= 8,
            'height_low': valid & (y < .011), 'height_mid': valid & (y >= .011) & (y < .014),
            'height_high': valid & (y >= .014),
            'hops_1_3': valid & (distance >= 1) & (distance <= 3),
            'hops_4_7': valid & (distance >= 4) & (distance <= 7),
            'hops_8_plus': valid & (distance >= 8), 'unlinked': valid & (distance < 0),
            'left': valid & (x < -.012), 'middle': valid & (abs(x) <= .012), 'right': valid & (x > .012)
        }
        for tags in [('height_low','height_mid','height_high'), ('hops_1_3','hops_4_7','hops_8_plus','unlinked'),
                     ('left','middle','right')]:
            require(sum(int(groups[g].sum()) for g in tags) == int(valid.sum()), 'Nonexhaustive strata')
        for model, tr in traces.items():
            for group, keep in dict(groups, own100=tr[:, 5] >= 4, own200=tr[:, 5] >= 8).items():
                if not keep.any():
                    continue
                t = tr[keep]
                digest = hashlib.sha256(t[:, 0].astype('<u4').tobytes()).hexdigest()
                stop = 9 if group in ('fixed', 'common200', 'own200', 'both200') else 5
                hold, positive, negative = t[:, 9:].reshape(len(t), 3, 9).transpose(1,2,0)
                a, b = positive - hold, hold - negative
                odd = (a + b) * .5
                for k in range(stop):
                    archive.append(dict(model=model, slats=slats, step=k, seconds=k/40, stroke_mm=min(9., k*6.75),
                        cohort=group, ids=len(t), id_sha256=digest, mass_g=t[:, 7].sum(),
                        positive_minus_hold_mm=a[k].mean(), hold_minus_negative_mm=b[k].mean(),
                        odd_mm=odd[k].mean(), median_odd_mm=np.median(odd[k]),
                        mass_mean_mm=np.average(odd[k], weights=t[:, 7]),
                        odd_mm_s=0 if not k else 40*(odd[k]-odd[k-1]).mean(),
                        hold_rms_mm=np.sqrt(np.mean(hold[k]**2)), initial_pair_rms_mm=np.sqrt(np.mean(t[:,8]**2)),
                        forward_fraction=np.mean(odd[k]>.05), reverse_fraction=np.mean(odd[k]<-.05),
                        bidirectional_fraction=np.mean((a[k]>.05)&(b[k]>.05))))
    return archive, inputs


def draw(path, models, lookup):
    ink, muted = '#152E3C', '#48606D'
    el = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="840" viewBox="0 0 1100 840" '
          'font-family="Arial,Helvetica,sans-serif" role="img" aria-labelledby="title desc">',
          '<title id="title">Indirect lateral response to a mirrored scoop pulse</title>',
          '<desc id="desc">Mean signed displacement over time and by initial height for the same screened IDs in each solver.</desc>',
          '<rect width="1100" height="840" fill="#F9FBFC"/>']

    def text(x,y,s,size=18,fill=ink,bold=False,anchor='start'):
        el.append(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def line(x1,y1,x2,y2,c='#CBD9DD',w=1):
        el.append(f'<line x1="{x1}" x2="{x2}" y1="{y1}" y2="{y2}" stroke="{c}" stroke-width="{w}"/>')

    text(32,46,'Mean lateral motion beyond the scoop surface (mm)',32,ink,True)
    text(32,79,'Same grain IDs across solvers within each slat count. Positive values follow the direction of the pulse.',20,muted)
    for i,model in enumerate(models):
        x=34+i*212
        line(x,113,x+32,113,COLORS[model],4)
        text(x+42,120,NAMES[model],19,COLORS[model],True)
    values=[float(v['odd_mm']) for (m,s,t,c),v in lookup.items() if c=='common100']
    low=min(0.,min(values));high=max(.01,max(values))
    unit=10**math.floor(math.log10((high-low)/4))
    tick=next(a*unit for a in (1,2,2.5,5,10) if a*unit>=(high-low)/4)
    lo,hi=math.floor(low/tick),math.ceil(high/tick)
    for j,s in enumerate([12,21]):
        left=103+529*j
        n=int(lookup[models[0],s,0,'common100']['ids'])
        text(left-68,172,f'{s} slats',24,ink,True)
        text(left+405,172,f'{n:,} shared IDs',19,muted,False,'end')
        def X(t):return left+405*t/4
        def Y(y):return 200+185*(hi-y/tick)/(hi-lo)
        for v in range(lo,hi+1):
            y=Y(v*tick)
            line(left,y,left+405,y,'#879EA7' if v==0 else '#CBD9DD')
            text(left-12,y+6,f'{v*tick:g}',17,muted,False,'end')
        line(X(4/3),200,X(4/3),385,'#81949B',1.7)
        for t in range(5):
            text(X(t),414,f'{25*t} ms',17,muted,False,'middle')
        for model in models:
            pts=[(X(t),Y(float(lookup[model,s,t,'common100']['odd_mm']))) for t in range(5)]
            for u,v in zip(pts[:-1],pts[1:]):line(*u,*v,COLORS[model],3)
            for xx,yy in pts:
                el.append(f'<circle cx="{xx}" cy="{yy}" r="3.8" fill="{COLORS[model]}"/>')
        line(left-70,446,left+415,446)
        text(left-68,478,'Initial height',18,muted,True)
        for i,(group,caption) in enumerate([('height_low','<11 mm'),('height_mid','11–14 mm'),('height_high','≥14 mm')]):
            text(left+160+120*i,478,caption,18,muted,True,'end')
            for m,model in enumerate(models):
                row=lookup.get((model,s,4,group))
                text(left+160+120*i,516+36*m,f"{float(row['odd_mm']):.4f}" if row else '—',19,ink,False,'end')
        for i,model in enumerate(models):
            text(left-68,516+36*i,NAMES[model],18,COLORS[model],True)
    line(33,711,1067,711)
    text(33,746,'The pulse reaches 9 mm at 33.3 ms. The height table shows the response at 100 ms.',19,muted)
    text(33,781,'A 5 mm clearance screen applies to the hold and both pulses in all five solvers through 100 ms.',19,muted)
    text(33,810,'Paired differences measure response to the drive. The force path remains unknown.',19,muted)
    svg='\n'.join(el+['</svg>', ''])
    ET.fromstring(svg)
    path.write_text(svg,encoding='utf8')


def tables(path, models, lookup):
    out = ['# Paired response at 100 ms', '',
           'All displacements are in mm. Each slat setting uses the same IDs across all five solvers.',
           'The two contrasts compare a pulse to the hold. Mean and median use half the difference',
           'between opposite pulses. The final column requires both contrasts to exceed 0.05 mm.',
           'See the [protocol](README.md) for clearance and selection limits.', '',
           '| Slats | Solver | IDs | P − H | H − N | Mean | Median | Both >0.05 mm |',
           '| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    def row(*values):
        out.append('| ' + ' | '.join(str(v) for v in values) + ' |')
    for s in (12, 21):
        for m in models:
            r = lookup[m, s, 4, 'common100']
            row(s, NAMES[m], f"{int(r['ids']):,}",
                *(f"{float(r[k]):.5f}" for k in ('positive_minus_hold_mm', 'hold_minus_negative_mm',
                                                'odd_mm', 'median_odd_mm')),
                f"{float(r['bidirectional_fraction']):.2%}")
    out += ['', '## Sensitivity to initial depth and screening', '',
            'Every entry is a mean signed response at 100 ms. The full-duration screen also',
            'requires clearance through 200 ms. Empty groups are omitted.', '',
            '| Slats | Group | IDs | Grain GPU | Compact TRACE | EXAMM - 10 | EXAMM - 11 | EXAMM - 12 |',
            '| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for s in (12, 21):
        for name, label in [('fixed', 'Before screening'), ('both100', 'Shared across both slat counts'),
                            ('common200', 'Clear through 200 ms'), ('height_low', 'Height below 11 mm'),
                            ('height_high', 'Height at least 14 mm'), ('hops_4_7', '4–7 initial hops'),
                            ('hops_8_plus', 'At least 8 initial hops'), ('middle', 'Within 12 mm of centre')]:
            values = [lookup.get((m, s, 4, name)) for m in models]
            if not any(values):
                continue
            require(all(values) and len({v['id_sha256'] for v in values}) == 1, 'Unequal subgroup IDs')
            row(s, label, f"{int(values[0]['ids']):,}", *(f"{float(v['odd_mm']):.5f}" for v in values))
    path.write_text('\n'.join(out) + '\n', encoding='utf8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path, nargs='?')
    parser.add_argument('new', type=Path, nargs='?')
    parser.add_argument('--out', type=Path, default=HERE)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    if args.new and not args.baseline:
        raise ValueError('Missing baseline directory')
    if args.baseline:
        rows, inputs = aggregate(args.baseline, args.new)
    else:
        with (args.out / 'Transmission.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
    require({r['model'] for r in rows} == set(NAMES), 'Missing one of five solvers')
    groups = {(r['model'], int(r['slats']), int(r['step']), r['cohort']):r for r in rows}
    require(len(groups)==len(rows), 'Duplicate records')
    models = [m for m in NAMES if any(k[0]==m for k in groups)]
    for s in (12,21):
        for t in range(5):
            a = [groups[m,s,t,'common100'] for m in models]
            require(len(set(v['id_sha256'] for v in a)) == 1, 'Unequal IDs')
        for m in models:
            for g in ['fixed','common100','both100','common200','height_low','height_mid','height_high',
                      'hops_1_3','hops_4_7','hops_8_plus','left','middle','right']:
                row = groups.get((m,s,4,g))
                if row:
                    print(m,s,g,row['ids'],*[round(float(row[key]),5) for key in [
                        'positive_minus_hold_mm','hold_minus_negative_mm','odd_mm','median_odd_mm','bidirectional_fraction']])
    tables(args.out/'TransmissionTables.md', models, groups)
    draw(args.out/'Transmission.svg',models,groups)
    if args.baseline:
        save(args.out/'TransmissionInputs.csv',inputs)
        save(args.out/'Transmission.csv',rows)


if __name__ == '__main__':
    main()
