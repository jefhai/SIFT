"""Audit the complete comparison and summarize GPU time by command phase."""
from argparse import ArgumentParser
from html import escape
from math import ceil
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree

from Plot import FIELDS, FOCUS, MODELS, read, require, save, validate

BASE = Path(__file__).resolve().parent
PHASES = [
    ('Still', 1, 18), ('Lower', 19, 42), ('Sweep', 43, 74), ('Lift', 75, 100),
    ('Hold', 101, 124), ('Tip', 125, 165), ('Finish', 166, 184), ('Whole stroke', 1, 184)
]
LABELS = {
    'Grain': ('Grain GPU', '#265E9E'), 'TRACE': ('Compact TRACE', '#B74E13'),
    'EXAMM10': ('EXAMM - 10', '#77349B'), 'EXAMM11': ('EXAMM - 11', '#A12C43'),
    'EXAMM12': ('EXAMM - 12', '#00716A')
}


def summarize(directory):
    data = {field:read(directory/(field+'.csv')) for field in FIELDS}
    _, averages = validate(data)
    require([r['model'] for r in averages] in [MODELS, FOCUS], 'Use the comparison capture')
    clocks = {(r['model'],int(r['repeat']),int(r['frame'])):float(r['gpu_ms']) for r in data['frames']}
    out = []
    for model in FOCUS:
        total = 0
        for phase, start, end in PHASES:
            runs = [mean(clocks[model,i,j] for j in range(start,end+1)) for i in range(1,4)]
            duration = mean(runs)*(end-start+1)
            if start==1 and end==184:
                require(abs(total-duration)<1e-8, 'Missing one or more stroke intervals')
            else:
                total += duration
            out.append(dict(model=model, phase=phase, first_frame=start, last_frame=end,
                            run1_ms=runs[0], run2_ms=runs[1], run3_ms=runs[2],
                            mean_ms=mean(runs), low_ms=min(runs), high_ms=max(runs),
                            total_phase_ms=duration))
    return out


def draw(rows):
    lookup = {(r['model'],r['phase']):r for r in rows}
    limit = max(5,5*ceil(max(r['high_ms'] for r in rows)/5))
    ink, muted = '#152E3C', '#45606F'
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="773" viewBox="0 0 1220 773" '
           'role="img" aria-labelledby="title desc" font-family="Arial, Helvetica, sans-serif">',
           '<title id="title">Where the solvers spend GPU time</title>',
           '<desc id="desc">Five solvers compared across seven phases of an identical 184 frame stroke. '
           'Bars show the average GPU cost per frame in each phase. Whiskers show the range of three '
           'run means. The last row weights each phase by frame count.</desc>']

    def text(x,y,value,size=19,c=ink,bold=False,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{anchor}">{escape(value)}</text>')

    def rect(x,y,w,h,c,r=0):
        out.append(f'<rect x="{x:.3f}" y="{y}" width="{w:.3f}" height="{h}" rx="{r}" fill="{c}"/>')

    def line(x1,y1,x2,y2,c=ink,width=1.7):
        out.append(f'<line x1="{x1:.3f}" y1="{y1}" x2="{x2:.3f}" y2="{y2}" stroke="{c}" stroke-width="{width}"/>')

    rect(0,0,1220,773,'#F7FAFA')
    rect(0,0,1220,8,'#77349B')
    text(34,54,'Where the solvers spend GPU time',34,ink,True)
    text(34,91,'Average milliseconds per frame in each phase    /    Three runs per solver    /    EXAMM - 10 uses DEM',21,muted)
    rect(34,115,1152,2,'#C9D9DA')
    text(34,155,'Motion',20,ink,True)
    text(220,155,'Frames',19,muted,False,'end')
    for i,model in enumerate(FOCUS):
        label,color = LABELS[model]
        text(337+190*i,155,label,21,color,True,'middle')
    for j,(phase,start,end) in enumerate(PHASES):
        y=202+59*j
        final=j==len(PHASES)-1
        rect(18,y-28,1184,56,'#DDEBEA' if final else '#EAF0F3' if j%2==0 else '#F7FAFA',5)
        text(34,y+7,phase,18,ink,True)
        text(220,y+7,f'{start}–{end}',17,muted,False,'end')
        for i,model in enumerate(FOCUS):
            row=lookup[model,phase]
            x=246+190*i
            color=LABELS[model][1]
            span=98/limit
            rect(x,y-6,98,12,'#D1DDDF',4)
            rect(x,y-7,row['mean_ms']*span,14,color,4)
            a,b=x+row['low_ms']*span,x+row['high_ms']*span
            line(a,y,b,y)
            for v in (a,b):
                line(v,y-10,v,y+10)
            text(x+169,y+7,f"{row['mean_ms']:.2f}",19,ink,True,'end')
    rect(34,664,1152,2,'#C9D9DA')
    text(34,705,f'All bars use a 0–{limit} ms scale. The black ticks mark the lowest and highest of the three run means.',20,muted)
    text(34,739,'The final row averages all 184 frames. Native solver times exclude rendering and audit readback.',20,muted)
    svg='\n'.join(out+['</svg>',''])
    ElementTree.fromstring(svg)
    return svg


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('source',nargs='?',type=Path,default=BASE)
    parser.add_argument('--out',type=Path,default=BASE)
    args=parser.parse_args()
    rows=summarize(args.source)
    args.out.mkdir(exist_ok=True,parents=True)
    save(args.out/'phases.csv',rows)
    (args.out/'StrokeTime.svg').write_text(draw(rows),encoding='utf8')
    for r in rows:
        if r['phase']=='Whole stroke':
            print(r['model'],*(f'{r[k]:.3f}' for k in ('low_ms','mean_ms','high_ms')))
