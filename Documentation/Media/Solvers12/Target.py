"""Reconstruct cumulative D3D11 time savings against the local compact TRACE run."""
from argparse import ArgumentParser
from html import escape
from math import ceil, floor, isclose
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree
from Plot import FIELDS, FOCUS, read, require, save, validate
from StrokeTime import LABELS, PHASES

HERE=Path(__file__).resolve().parent
SOLVERS=[m for m in FOCUS if m!='TRACE']
GOAL=30.


def savings(value,control):
    require(value>0 and control>0,'Timing must be positive')
    return 100*(1-value/control)


def audit(folder):
    tables={field:read(folder/(field+'.csv')) for field in FIELDS}
    runs,means=validate(tables)
    scores={r['model']:r for r in means}
    by_run={(r['model'],r['repeat']):r for r in runs}
    times={(r['model'],int(r['repeat']),int(r['frame'])):float(r['gpu_ms']) for r in tables['frames']}
    timeline=[]
    totals={m:[0.,0.,0.] for m in FOCUS}
    for f in range(1,185):
        for model in FOCUS:
            for run in range(3):
                totals[model][run]+=times[model,run+1,f]
        for model in SOLVERS:
            ref,elapsed=totals['TRACE'],totals[model]
            individual=[savings(a,b) for a,b in zip(elapsed,ref)]
            timeline.append(dict(model=model,frame=f,seconds=f/60,
                mean_cumulative_ms=mean(elapsed),trace_cumulative_ms=mean(ref),
                gpu_saved_pct=savings(mean(elapsed),mean(ref)),
                **{f'run{i+1}_saved_pct':v for i,v in enumerate(individual)}))
    summary=[]
    for model in SOLVERS:
        def gain(field):return savings(scores[model][field],scores['TRACE'][field])
        def block(first,last):
            def total(m):return sum(times[m,r,f] for f in range(first,last+1) for r in range(1,4))
            return savings(total(model),total('TRACE'))
        row=next(r for r in timeline if r['frame']==184 and r['model']==model)
        require(isclose(row['gpu_saved_pct'],gain('mean_ms'),abs_tol=1.e-9),'Cumulative time mismatch')
        paired=[savings(by_run[model,r]['mean_ms'],by_run['TRACE',r]['mean_ms']) for r in range(1,4)]
        require(all(abs(row[f'run{i+1}_saved_pct']-v)<1.e-9 for i,v in enumerate(paired)),'Paired timing mismatch')
        summary.append(dict(model=model,baseline='TRACE',target_pct=GOAL,mean_gpu_ms=scores[model]['mean_ms'],
            target_gpu_ms=scores['TRACE']['mean_ms']*(1-GOAL/100),gpu_saved_pct=gain('mean_ms'),
            p95_saved_pct=gain('p95_ms'),through_wait_saved_pct=gain('through_wait_ms'),
            first_100_saved_pct=block(1,100),last_84_saved_pct=block(101,184),
            min_run_saved_pct=min(paired),max_run_saved_pct=max(paired),
            matching_runs_at_goal=sum(v>=GOAL for v in paired),met_gpu_goal=int(gain('mean_ms')>=GOAL)))
    return timeline,summary


def draw(rows,summary):
    dark='#132F3D';muted='#465E6C';rule='#CBDEE1'
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="856" viewBox="0 0 1200 856" '
         'role="img" aria-labelledby="title desc" font-family="Arial,Helvetica,sans-serif">',
         '<title id="title">Cumulative GPU time saved against compact TRACE</title>',
         '<desc id="desc">Each point sums measured frame cost from the beginning of a scoop stroke. '
         'Positive values indicate lower cost. The dashed line marks the 30 percent target. '
         'The table compares mean GPU cost, the 95th percentile and host time through synchronization.</desc>']
    def rect(x,y,w,h,c):
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')
    def line(x,y,X,Y,c=rule,w=1,dash=''):
        out.append(f'<line x1="{x}" y1="{y}" x2="{X}" y2="{Y}" stroke="{c}" stroke-width="{w}" {dash}/>')
    def text(x,y,s,size=18,c=dark,bold=False,anchor='start'):
        out.append(f'<text x="{x}" y="{y}" fill="{c}" text-anchor="{anchor}" '
                   f'font-size="{size}" font-weight="{700 if bold else 400}">{escape(str(s))}</text>')
    rect(0,0,1200,856,'#F8FBFA')
    rect(0,0,1200,8,'#24685D')
    text(32,55,'GPU time saved against compact TRACE',34,dark,True)
    text(32,92,'Cumulative cost from frame 1 through each point    /    1,850,398 grains    /    Three runs per solver',20,muted)
    values=[r['gpu_saved_pct'] for r in rows]+[0,GOAL]
    step=next(i for i in (5,10,15,20,25,30,40,50,75,100,200,500,1000,5000) if (max(values)-min(values))/i<=7)
    lo=floor(min(values)/step)*step
    hi=ceil(max(values)/step)*step
    x=lambda f:round(110+1040*(f-1)/183,2)
    y=lambda v:round(431-246*(v-lo)/(hi-lo),2)
    for i,m in enumerate(SOLVERS):
        name,color=LABELS[m]
        left=38+216*i
        line(left,128,left+28,128,color,4)
        text(left+40,134,name,19,color,True)
    line(949,128,982,128,dark,2,'stroke-dasharray="6 4"')
    text(994,134,'30% target',19,dark,True)
    for phase,f,last in PHASES[:-1]:
        text((x(f)+x(last))/2,172,phase,16,muted,False,'middle')
        line(x(f),182,x(f),431)
        text(x(f),458,f,16,muted,False,'middle')
    line(x(184),182,x(184),431)
    text(x(184),458,184,16,muted,False,'middle')
    text(32,458,'Frame',16,muted,True)
    for tick in range(lo,hi+1,step):
        line(110,y(tick),1150,y(tick),rule if tick else '#7D959B')
        text(96,y(tick)+5,str(tick)+'%',16,muted,False,'end')
    line(110,y(GOAL),1150,y(GOAL),dark,1.8,'stroke-dasharray="6 4"')
    for m in SOLVERS:
        color=LABELS[m][1]
        series=[r for r in rows if r['model']==m]
        points=' '.join(f"{x(r['frame'])},{y(r['gpu_saved_pct'])}" for r in series)
        out.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round"/>')
        out.append(f'<circle cx="1150" cy="{y(series[-1]["gpu_saved_pct"])}" r="4.2" fill="{color}"/>')
    text(34,512,'Whole stroke',21,dark,True)
    columns=[(381,'Mean GPU'),(596,'GPU p95'),(898,'Host through wait'),(1150,'Runs at target')]
    for xx,label in columns:text(xx,512,label,19,dark,True,'end')
    line(32,527,1167,527)
    for i,r in enumerate(summary):
        yy=554+i*44
        name,color=LABELS[r['model']]
        if i%2:rect(30,yy-24,1140,43,'#EBF2F3')
        text(40,yy+5,name,19,color,True)
        for (xx,_),field in zip(columns,['gpu_saved_pct','p95_saved_pct','through_wait_saved_pct']):
            text(xx,yy+5,f"{r[field]:+.2f}%",19,dark,True,'end')
        text(1150,yy+5,f"{r['matching_runs_at_goal']} of 3",19,dark,True,'end')
    line(32,718,1167,718)
    text(34,755,'Positive values mean lower cost. Runs at target compare the same repetition number with compact TRACE.',18,muted)
    text(34,790,'The goal applies to average GPU time over all 184 frames. The other columns show separate timing measures.',18,muted)
    text(34,825,'These measurements exclude drawing. Geometry and motion need separate checks.',18,muted)
    svg='\n'.join(out+['</svg>',''])
    ElementTree.fromstring(svg)
    return svg


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path,nargs='?',default=HERE)
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    rows,summary=audit(args.input)
    args.out.mkdir(parents=True,exist_ok=True)
    save(args.out/'target.csv',summary)
    save(args.out/'cumulative.csv',rows)
    (args.out/'Target.svg').write_text(draw(rows,summary),encoding='utf8')
    for r in summary:print(r['model'],round(r['gpu_saved_pct'],2),'percent saved')
