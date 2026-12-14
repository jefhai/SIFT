"""Draw matched 144-grain carry tests from Report.py's frames.csv using the standard library."""
from pathlib import Path
import argparse, csv, math
from html import escape
import xml.etree.ElementTree as ET

ink='#142c3c'
muted='#486071'
grid='#dae3e7'
style={
    'DEM':('DEM reference',ink,'','circle'),
    'TRACE':('Compact TRACE','#3764bf','13 7','diamond'),
    'EXAMM12':('EXAMM-12','#bd4b1c','4 6','square'),
    'EXAMM13':('EXAMM-13','#007762','','triangle'),
}
frames=tuple(range(32))
widths=(8,16)
times=[(i-23)*12.5 for i in frames]
fields=['p95_mm','held_g','rmse_mm']

def series(source,speed):
    samples={}
    with (source/'frames.csv').open(newline='',encoding='utf-8-sig') as fp:
        for r in csv.DictReader(fp):
            if int(r['speed_mm_s'])!=speed:continue
            arm=r['solver']
            w=int(r['width'])
            f=int(r['frame'])
            if w not in widths or arm not in style or f not in frames:raise ValueError('Unexpected case')
            if float(r['ms_vs_stop'])!=times[f]:raise ValueError('Unexpected timing')
            if (w,arm,f) in samples:raise ValueError('Duplicate frame')
            samples[w,arm,f]=[float(r[k]) for k in fields]
    if len(samples)!=len(style)*len(widths)*len(frames):raise ValueError('Need both stack sizes and all 32 matched frames for all four arms')
    mass=samples[8,'DEM',0][1]
    if not 0<mass<1:raise ValueError('Unexpected starting mass')
    out={}
    for w in widths:
        for arm in style:
            if abs(samples[w,arm,0][1]-mass)>1e-8:raise ValueError('Starting payloads differ')
            for f in frames:
                v=samples[w,arm,f]
                if not all(map(math.isfinite,v)):raise ValueError('Invalid frame')
                if v[1]<0 or v[1]>mass+1e-8 or v[2]<0:raise ValueError('Invalid mass or RMS')
                v[1]=100*v[1]/mass
            for j in range(3):out[w,arm,j]=[samples[w,arm,f][j] for f in frames]
    return mass,out

def axis(j,values):
    if j==1:return -4,104,[0,25,50,75,100]
    lo=min(0,min(values))
    hi=max(max(values),.001)
    rough=(hi-lo)/4.6
    base=10**math.floor(math.log10(rough))
    step=next(k*base for k in (1,1.5,2,2.5,3,4,5,6,8,10) if k*base>=rough)
    indices=list(range(math.floor(lo/step),math.ceil(hi/step)+1))
    ticks=[k*step for k in indices]
    return ticks[0]-.04*step,ticks[-1]+.1*step,ticks

def draw(dest,speed,mass,data):
    title=f'Equal-load lift at {speed} mm/s' if speed else 'Equal-load stationary control'
    note='The deck rises from 100 mm to '+format(100+speed*.25,'g')+' mm in 250 ms, then stops.' if speed else 'The deck remains at 100 mm. Zero marks the matched comparison time.'
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1520" height="1250" viewBox="0 0 1520 1250" role="img" aria-labelledby="title desc">',
         f'<title id="title">{escape(title)} in SIFT</title>',
         '<desc id="desc">Each column follows the same 144 original grain IDs. Top charts show the height of their 95th percentile above the deck. Middle charts show mass remaining over the deck. Lower charts show root mean square position error relative to an independently integrated reference.</desc>',
         '<rect width="1520" height="1250" fill="white"/>',
         '<g font-family="Segoe UI, Arial, sans-serif" font-variant-numeric="tabular-nums">']
    add=svg.append
    def text(x,y,value,size=19,color=ink,weight=400,align='start'):
        add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{align}">{escape(str(value))}</text>')
    def line(x,y,x2,y2,c=grid,lw=1.6,dash=''):
        pattern=(f' stroke-dasharray="{dash}"' if dash else '')
        add(f'<path d="M{x:.2f} {y:.2f} L{x2:.2f} {y2:.2f}" stroke="{c}" stroke-width="{lw}" fill="none"{pattern}/>')
    def marker(x,y,arm):
        label,c,dash,shape=style[arm]
        if shape=='circle':path='<circle r="5.3"/>'
        elif shape=='diamond':path='<path d="M0 -7L7 0L0 7L-7 0Z"/>'
        elif shape=='square':path='<rect x="-5.3" y="-5.3" width="10.6" height="10.6"/>'
        else:path='<path d="M0 -7.5L7 5.4L-7 5.4Z"/>'
        add(f'<g transform="translate({x:.2f} {y:.2f})" fill="{c}" stroke="white" stroke-width="1.7">{path}</g>')
    text(52,43,'SIFT    /    GRANULAR DYNAMICS      •      CONTROLLED TRANSPORT',18,muted,650)
    text(52,99,title,44,ink,700)
    text(52,140,note,22,muted)
    text(1468,99,f'144 grains   ·   {mass:.4f} g',24,ink,600,'end')
    text(1468,140,'12.5 ms between samples',20,muted,400,'end')
    for x,arm in zip((56,359,693,974),style):
        label,color,dash,_=style[arm]
        line(x,189,x+67,189,color,3.7,dash)
        marker(x+33,189,arm)
        text(x+81,196,label,21,color,650)
    if speed:
        line(1260,175,1260,202,'#92602e',2.4,'5 4')
        text(1277,196,'Stop at 0 ms',21,'#855124',600)
    line(52,220,1468,220,'#aec0ca')
    lefts=[137,871];L=590
    def dx(t):return L*(t+287.5)/387.5
    for i,left in enumerate(lefts):
        text(left,263,'A    Six-grain stacks' if i==0 else 'B    Three-grain stacks',26,ink,700)
        text(left+L,263,('24 columns' if i==0 else '48 columns'),19,muted,500,'end')
        if speed:
            text(left+dx(-250),298,'Lift begins',17,muted,500,'middle')
            text(left+dx(0),298,'Stop',17,'#855124',650,'middle')
    for j,(top,H,label) in enumerate([(314,213,'P95 height (mm)'),(572,171,'Mass over deck (%)'),(786,205,'Position RMSE (mm)')]):
        lo,hi,ticks=axis(j,[v for w in widths for arm in style for v in data[w,arm,j]])
        def Y(value):return top+H*(hi-value)/(hi-lo)
        for w,left in zip(widths,lefts):
            def X(t):return left+dx(t)
            if speed:
                add(f'<rect x="{left}" y="{top}" width="{dx(-250):.2f}" height="{H}" fill="#edf2f5"/>')
                add(f'<rect x="{X(0):.2f}" y="{top}" width="{L-dx(0):.2f}" height="{H}" fill="#fdf4e9"/>')
            for t in (-250,-200,-150,-100,-50,0,50,100):
                line(X(t),top,X(t),top+H,'#e3e9eb',1.15)
                if j==2:text(X(t),top+H+32,str(t).replace('-','−'),18,muted,400,'middle')
            for tick in ticks:
                line(left,Y(tick),left+L,Y(tick),grid if tick else '#b4c6ce',1.4)
                text(left-13,Y(tick)+6,format(tick,'.5g').replace('-','−'),18,muted,400,'end')
            if speed:
                line(X(-250),top,X(-250),top+H,'#9eaeb9',1.5,'5 4')
                line(X(0),top,X(0),top+H,'#92602e',2.1,'5 4')
            add(f'<g transform="translate({left-94} {top+H/2}) rotate(-90)">')
            text(0,0,label,19,ink,600,'middle')
            add('</g>')
            points={}
            for arm,(name,c,dash,shape) in style.items():
                values=data[w,arm,j]
                points[arm]=[(X(t),Y(v)) for t,v in zip(times,values)]
                coords=' '.join(f'{x:.2f},{y:.2f}' for x,y in points[arm])
                pattern=(f' stroke-dasharray="{dash}"' if dash else '')
                add(f'<polyline points="{coords}" fill="none" stroke="{c}" stroke-width="3.4" stroke-linejoin="round"{pattern}><title>{name} · {label}</title></polyline>')
            for pos,arm in enumerate(style):
                for frame in range(1+pos*2,32,8):
                    marker(*points[arm][frame],arm)
            if j==2:text(left+L/2,1060,'Time from stop (ms)' if speed else 'Matched time (ms)',21,ink,600,'middle')
    line(52,1094,1468,1094,'#aec0ca')
    text(52,1133,'P95 follows the original grain centres relative to the moving deck. Mass includes centres over the floor, even in flight.',19,muted)
    text(52,1168,'Position RMSE uses all 144 IDs in three dimensions against the DEM reference. Each curve connects 32 measured samples.',19,muted)
    text(52,1203,'Markers are staggered so that coincident curves remain visible. The columns are separate and the deck is solid beneath them.',19,muted)
    svg.append('</g></svg>')
    markup='\n'.join(svg)+'\n'
    ET.fromstring(markup)
    dest.write_text(markup,encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description='Plot equal-load transport from the frozen Report.py frame table.')
    p.add_argument('results',type=Path,help='Folder containing frames.csv')
    p.add_argument('out',type=Path,help='SVG destination folder')
    p.add_argument('--speed',choices=[0,130,260],type=int,nargs='+',default=[260,130,0])
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    for speed in a.speed:
        path=a.out/f'Transport-{speed}.svg'
        draw(path,speed,*series(a.results,speed))
        print(path)
