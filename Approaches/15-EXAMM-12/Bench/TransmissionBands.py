"""Compare both slat settings with identical grain IDs from Transmission.csv."""
from argparse import ArgumentParser
import csv
from html import escape
import hashlib
from math import isfinite
from pathlib import Path
from xml.etree import ElementTree

BASE = Path(__file__).resolve().parents[3]/'Documentation/Media/Solvers12'
LABELS = {
    'Grain': ('Grain GPU', '#265E9E'), 'TRACE': ('Compact TRACE', '#B74E13'),
    'EXAMM10': ('EXAMM - 10', '#77349B'), 'EXAMM11': ('EXAMM - 11', '#A12C43'),
    'EXAMM12': ('EXAMM - 12', '#00716A'),
}
THRESHOLDS_UM = (1, 5, 10, 25, 50, 100, 250)


def read(path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['cohort'] == 'both100' and int(r['step']) == 4]
    lookup = {(int(r['slats']), r['model']): r for r in rows}
    if len(rows) != 10 or set(lookup) != {(s,m) for s in (12,21) for m in LABELS}:
        raise ValueError('Missing or repeated 100 ms records')
    ids = {(int(r['ids']), r['id_sha256']) for r in rows}
    if len(ids) != 1 or next(iter(ids))[0] <= 0:
        raise ValueError('The same nonempty ID group is required across both slat counts')
    for r in rows:
        n = int(r['ids'])
        p = float(r['bidirectional_fraction'])
        if not (0 <= p <= 1 and abs(n*p-round(n*p)) < 1e-6):
            raise ValueError('Unexpected paired count')
        if float(r['seconds']) != .1 or not isfinite(float(r['median_odd_mm'])):
            raise ValueError('Bad time point or median')
        a = float(r['positive_minus_hold_mm'])
        b = float(r['hold_minus_negative_mm'])
        if not abs(float(r['odd_mm']) - (a+b)/2) < 1e-9:
            raise ValueError('Signed displacement mismatch')
    return lookup


def distribution(folder, tracks, records):
    """Recompute the common-ID distribution from the original, hash-checked traces."""
    import numpy as np
    if len(tracks) not in (1, 2):
        raise ValueError('Expected one complete run or two split directories')
    with (folder/'TransmissionInputs.csv').open(newline='') as stream:
        manifest = {(int(r['slats']),r['model']):r for r in csv.DictReader(stream)}
    source = {}
    for key in records:
        slots, model = key
        path = tracks[-1 if model == 'EXAMM12' else 0]/f'{model}-{slots}.bin'
        if hashlib.sha256(path.read_bytes()).hexdigest() != manifest[key]['sha256']:
            raise ValueError('Pulse trace hash mismatch')
        source[key] = np.memmap(path, dtype='<f8', mode='r', shape=(16637,36))
    mask = np.logical_and.reduce([data[:,5]>=4 for data in source.values()])
    rows = []
    thresholds = []
    for (slots,model), data in source.items():
        ref = records[slots,model]
        ids = data[mask,0].astype('<u4')
        if hashlib.sha256(ids.tobytes()).hexdigest() != ref['id_sha256']:
            raise ValueError('Pulse ID digest mismatch')
        h,p,n = data[mask,9:].reshape(-1,3,9)[:,:,4].T
        a,b = p-h,h-n
        odd = (a+b)*.5
        for threshold in THRESHOLDS_UM:
            limit = threshold / 1000.
            follows = np.minimum(a,b)>limit
            count = int(follows.sum())
            thresholds.append(dict(model=model,slats=slots,seconds=.1,ids=len(ids),id_sha256=ref['id_sha256'],
                                   threshold_um=threshold,positive=int((a>limit).sum()),negative=int((b>limit).sum()),
                                   both=count,fraction=count/len(ids),
                                   both_sha256=hashlib.sha256(ids[follows].tobytes()).hexdigest()))
            if threshold==50 and count!=round(len(ids)*float(ref['bidirectional_fraction'])):
                raise ValueError('Bidirectional count differs from the matched contrasts')
        if abs(odd.mean()-float(ref['odd_mm'])) > 1e-10:
            raise ValueError('Recomputed mean differs from the archive')
        magnitudes = np.sort(np.abs(odd))[::-1]
        k = (len(odd)+99)//100
        weight = magnitudes[:k].sum()/magnitudes.sum() if magnitudes.sum() else 0.
        rows.append(dict(model=model, slats=slots, seconds=.1, ids=len(ids), id_sha256=ref['id_sha256'],
                         zero_response_ids=int((odd==0).sum()), both_over_50um=int(((a>.05)&(b>.05)).sum()),
                         forward_over_50um=int((odd>.05).sum()), reverse_over_50um=int((odd<-.05).sum()),
                         mean_um=1000*odd.mean(), median_um=1000*np.median(odd),
                         signed_p99_um=1000*np.quantile(odd,.99), top_ids=k,
                         top_fraction_of_absolute_response=weight))
    with (folder/'TransmissionDistribution.csv').open('w',newline='',encoding='utf8') as stream:
        writer=csv.DictWriter(stream, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    with (folder/'Bidirectional.csv').open('w',newline='',encoding='utf8') as stream:
        writer=csv.DictWriter(stream, list(thresholds[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(thresholds)


def render(records):
    ink, muted = '#152E3C', '#466371'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1150" height="864" viewBox="0 0 1150 864" '
           'font-family="Arial, Helvetica, sans-serif" role="img" aria-labelledby="title desc">',
           '<title id="title">Which grains follow the scoop in both directions?</title>',
           '<desc id="desc">Signed mean and median displacement in micrometres after 100 milliseconds, '
           'with the share following each pulse by more than 50 micrometres relative to a hold. '
           'One matched set of grain IDs is used for both slat counts and all five solvers.</desc>']

    def rect(x, y, w, h, color, radius=0):
        svg.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" rx="{radius}" fill="{color}"/>')

    def text(x,y,s,size=19,c=ink,bold=False,end=False):
        anchor = 'end' if end else 'start'
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{anchor}" fill="{c}">{escape(s)}</text>')

    def um(value):
        if value == 0:
            return '0'
        return f'{value:,.2f}' if abs(value)>=.005 else ('<0.01' if value>0 else '>−0.01')

    ids = int(next(iter(records.values()))['ids'])
    samples = [1000*float(r[field]) for r in records.values() for field in ('odd_mm','median_odd_mm')]
    lo,hi = min(0,min(samples)),max(.001,max(samples))
    max_percent = max(1,max(100*float(r['bidirectional_fraction']) for r in records.values()))
    x = lambda value: 246+262*(value-lo)/(hi-lo)
    rect(0,0,1150,864,'#F6F9FA')
    rect(0,0,1150,8,'#77349B')
    text(32,53,'Which grains follow the scoop in both directions?',32,ink,True)
    text(32,88,f'Same {ids:,} interior grains in both baskets and all five solvers    /    100 ms after pulse onset',20,muted)
    rect(32,113,1086,2,'#CBD9DD')
    text(32,150,'Solver',19,muted,True)
    text(246,150,'Signed motion',19,muted,True)
    text(629,150,'Mean (µm)',19,muted,True,True)
    text(766,150,'Median (µm)',19,muted,True,True)
    text(821,150,'Followed both pulses',19,muted,True)
    for j,slots in enumerate((12,21)):
        y = 188+j*291
        text(32,y,f'{slots} slats',22,ink,True)
        text(148,y,f'{109/(slots+1)-3:.2f} mm opening',18,muted)
        for i,(model,(label,color)) in enumerate(LABELS.items()):
            row = records[slots,model]
            pos = y+34+46*i
            mean,mid = (1000*float(row[k]) for k in ('odd_mm','median_odd_mm'))
            pct = 100*float(row['bidirectional_fraction'])
            rect(18,pos-21,1114,43, '#E4EFF0' if model=='EXAMM12' else ('#ECF1F4' if i%2==0 else '#F6F9FA'),4)
            text(32,pos+7,label,20,color,True)
            rect(246,pos-4,262,8,'#D5E1E5',4)
            rect(min(x(0),x(mean)),pos-6,abs(x(0)-x(mean)),12,color,3)
            if lo < 0:
                rect(x(0)-.75,pos-10,1.5,20,'#536973')
            svg.append(f'<circle cx="{x(mid):.2f}" cy="{pos}" r="5.6" fill="#FFFFFF" stroke="{ink}" stroke-width="2.5"/>')
            text(629,pos+7,um(mean),20,ink,True,True)
            text(766,pos+7,um(mid),20,ink,False,True)
            rect(821,pos-5,178,10,'#D5E1E5',4)
            rect(821,pos-5,178*pct/max_percent,10,color,4)
            text(1118,pos+7,f'{pct:.2f}%',20,ink,True,True)
    rect(32,743,1086,2,'#CBD9DD')
    text(32,782,'Bar length shows mean signed motion. White dots mark medians. Both baskets use the same scales.',19,muted)
    text(32,814,'The right bar counts a grain only if it follows each opposing pulse by more than 50 µm relative to a hold.',19,muted)
    text(32,845,f'The percentage scale runs from 0 to {max_percent:.2f}%. A positive displacement follows the pulse.',19,muted)
    result = '\n'.join(svg+['</svg>', ''])
    ElementTree.fromstring(result)
    return result


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?', type=Path, default=BASE)
    parser.add_argument('--tracks',type=Path,nargs='+',help='One pulse directory or separate prior and new runs')
    args = parser.parse_args()
    records = read(args.directory/'Transmission.csv')
    if args.tracks:
        distribution(args.directory,args.tracks,records)
    (args.directory/'TransmissionBands.svg').write_text(render(records), encoding='utf8')
    for (s,m),r in records.items():
        print(m, s, r['ids'], float(r['odd_mm'])*1000, float(r['median_odd_mm'])*1000,
              round(int(r['ids'])*float(r['bidirectional_fraction'])))
