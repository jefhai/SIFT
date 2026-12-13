"""Build standalone SVGs from recorded scene and overlap statistics."""
from pathlib import Path
from html import escape
import csv
import math
import numpy as np

HERE=Path(__file__).resolve().parent
INK,GRAY,TEAL,REF,CTRL='#123044','#466070','#007565','#6750AA','#B24C1F'
def source(name):
    with (HERE/name).open() as stream:
        return list(csv.DictReader(stream))
def values(rows,field):
    return np.asarray([float(r[field]) for r in rows])
def select(rows,d=3,m='Graph'):
    return [r for r in rows if r['model']==m and int(r['dim'])==d]
def text(x,y,t,size=16,c=INK,weight=400,align='start'):
    emit(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{align}" fill="{c}" font-size="{size}" font-weight="{weight}">{escape(str(t))}</text>')
def path(points,c,w=1,dash='none'):
    pts='L'.join(f'{a:.2f},{b:.2f}' for a,b in points)
    emit(f'<path d="M{pts}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-dasharray="{dash}"/>')
def dot(x,y,c,r=3.6,opacity=.75):
    emit(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{c}" opacity="{opacity}"/>')
def start(fig,h,title,subtitle,desc):
    parts.clear()
    emit(f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{h}" viewBox="0 0 960 {h}" role="img" aria-labelledby="title description">')
    emit(f'<title id="title">{escape(title)}</title><desc id="description">{escape(desc)}</desc>')
    emit(f'<g font-family="Arial, Helvetica, sans-serif"><rect width="960" height="{h}" fill="#FAFCFD"/><rect width="960" height="6" fill="{TEAL}"/>')
    text(30,46,title,27,INK,700)
    text(930,44,'FIGURE '+str(fig),16,TEAL,700,'end')
    text(30,74,subtitle,17,GRAY)
def finish(fig):
    emit('</g></svg>')
    (HERE/f'Figure{fig}.svg').write_text('\n'.join(parts)+'\n',encoding='utf8',newline='\n')
def axes(left,top,w,h,xt,yt,x_label,xf=lambda v:f'{v:g}',yf=lambda v:f'{v:g}'):
    X=lambda v:left+w*(v-xt[0])/(xt[-1]-xt[0])
    Y=lambda v:top+h-h*(v-yt[0])/(yt[-1]-yt[0])
    for v in yt:
        path([(left,Y(v)),(left+w,Y(v))],'#D3E1E6')
        text(left-8,Y(v)+5,yf(v),14,GRAY,400,'end')
    for v in xt:text(X(v),top+h+21,xf(v),14,GRAY,400,'middle')
    text(left+w/2,top+h+43,x_label,15,GRAY,400,'middle')
    return X,Y
def key(x,y,c,label,dash='none'):
    path([(x,y),(x+32,y)],c,3,dash)
    text(x+40,y+5,label,15,c,700)
def corr(x,y):return np.corrcoef(x,y)[0,1]

def scaling():
    data=select(scenes)
    n=values(data,'particles')/1000
    rmse=values(data,'mean_rmse')
    ms=values(data,'wall_ms_per_step')
    slope,b=np.polyfit(n,ms,1)
    samples=[1,60,150,225,299]
    at=lambda step:[r for r in contacts if int(r['step'])==step]
    obs=values(at(300),'reference_edges')/1000
    pred=values(at(300),'predicted_edges')/1000
    ratio=np.median(pred/obs)
    profiles=[]
    for group in ['predicted_edges','reference_edges']:
        profiles.append([np.median(values(at(t),group)/values(at(t),'particles')) for t in samples])
    print('Scaling',corr(n,rmse),slope,corr(n,ms),ms.mean(),ratio,profiles)
    start(13,805,'3D Sand · Scaling with scene size',
          'EXAMM - 7   ·   100 test scenes   ·   300 steps per scene   ·   Each point in A, C and D represents one scene.',
          f'Position error and particle count have a correlation of {corr(n,rmse):.2f}. The median final pair count is {ratio:.2f} times the reference.')
    text(30,113,'A    Mean position RMSE',18,INK,700)
    text(495,113,'B    Median active pairs per particle',18,INK,700)
    text(30,139,f'Pearson r = {corr(n,rmse):.2f}',16,GRAY)
    key(495,134,TEAL,'EXAMM - 7')
    key(660,134,REF,'MPM reference','7 4')
    counts=[4,8,12,16,20]
    thousands=lambda t:f'{t:g}k'
    X,Y=axes(76,164,370,184,counts,np.linspace(0,.4,5),'Particles',thousands)
    for a,v in zip(n,rmse):dot(X(a),Y(v),TEAL)
    top=math.ceil(np.max(profiles)/4)*4
    X,Y=axes(545,164,368,184,samples,np.linspace(0,top,5),'Rollout step')
    for line,color,dash in zip(profiles,[TEAL,REF],['none','7 4']):
        path([(X(t),Y(y)) for t,y in zip(samples,line)],color,2.7,dash)
        for t,y in zip(samples,line):dot(X(t),Y(y),color,4,1)
    text(30,432,'C    Process wall time per step in ms',18,INK,700)
    text(30,458,f'Linear fit    {slope:.2f} ms per 1,000 particles',16,GRAY)
    text(495,432,'D    Final predicted vs reference pairs',18,INK,700)
    text(495,458,f'Median ratio    {ratio:.3f}×     ·     Dashed line shows parity',16,GRAY)
    ymax=math.ceil(ms.max()/10)*10
    X,Y=axes(76,484,370,184,counts,np.linspace(0,ymax,5),'Particles',thousands)
    path([(X(a),Y(slope*a+b)) for a in (min(n),max(n))],GRAY,2,'7 4')
    for a,v in zip(n,ms):dot(X(a),Y(v),CTRL)
    top=math.ceil(pred.max()/100)*100
    X,Y=axes(554,484,359,184,[0,40,80,120,160],np.linspace(0,top,5),'Reference pairs',thousands,thousands)
    path([(X(0),Y(0)),(X(160),Y(160))],GRAY,2,'7 4')
    for a,v in zip(obs,pred):dot(X(a),Y(v),TEAL)
    path([(30,732),(930,732)],'#C8D8DD')
    text(30,759,'Active pairs use the TRACE distance cutoff of 0.025. Each unordered pair counts once.',16,GRAY)
    text(30,783,'CPU wall time includes startup and file I/O with six concurrent workers. No GPU timing is shown.',16,GRAY)
    finish(13)

def comparisons():
    colors={'Graph':TEAL,'Uniform':CTRL,'TRACE':REF}
    start(16,822,'Sand · Position error and particle overlap',
          'EXAMM - 7 with learned or uniform neighbour weights   ·   30 scenes in 2D and 100 in 3D',
          'Trajectories for both discrete solvers. Panel B also shows TRACE errors derived from the published appendix.')
    key(30,105,TEAL,'Learned · 2D')
    key(245,105,TEAL,'Learned · 3D','8 5')
    key(495,105,CTRL,'Uniform · 2D')
    key(715,105,CTRL,'Uniform · 3D','8 5')
    text(30,148,'A    Mean position RMSE by step',18,INK,700)
    text(495,148,'C    Mean overlap as % of diameter',18,INK,700)
    for x,metric in [(76,'mean_rmse'),(544,'mean_overlap_pct')]:
        ceiling=.25 if x==76 else math.ceil(max(values(curves,metric))/4)*4
        if x==76 and max(values(curves,metric))>.25:ceiling=.30
        ticks=np.linspace(0,ceiling,6 if x==76 else 5)
        X,Y=axes(x,175,370,205,[0,75,150,225,300],ticks,'Rollout step')
        for m in ['Uniform','Graph']:
            for d in [2,3]:
                y=values(select(curves,d,m),metric)
                assert len(y)==300 and max(y)<=ceiling
                path([(X(i+1),Y(v)) for i,v in enumerate(y)],colors[m],2.3,'none' if d==2 else '8 5')
    text(30,466,'B    Distribution of mean position RMSE across scenes',18,INK,700)
    text(30,493,'Boxes span the middle 50% of scenes. Lines extend to the extremes. Labels show medians.',16,GRAY)
    series=[]
    for d in [2,3]:
        for m in ['Graph','Uniform','TRACE']:
            data=select(scenes,d,m if m!='TRACE' else 'Graph')
            y=values(data,'published_trace_rmse' if m=='TRACE' else 'mean_rmse')
            series.append((d,m,np.percentile(y,[0,25,50,75,100])))
    maximum=max(row[2][-1] for row in series)
    top=math.ceil(maximum*10)/10
    X=lambda v:230+590*v/top
    for v in np.arange(0,top+.001,.1):
        path([(X(v),508),(X(v),709)],'#D3E1E6')
        text(X(v),729,f'{v:.1f}',14,GRAY,400,'middle')
    for idx,(d,m,stats) in enumerate(series):
        y=524+idx*31+int(d==3)*11
        c=colors[m]
        lo,q1,mid,q3,hi=map(X,stats)
        if idx%3==0:text(30,y+36,f'{d}D',18,INK,700)
        text(83,y+5,{'Graph':'Learned','Uniform':'Uniform','TRACE':'TRACE'}[m],16,c,700)
        path([(lo,y),(hi,y)],c,1.8)
        for a in [lo,hi]:path([(a,y-5),(a,y+5)],c,1.8)
        emit(f'<rect x="{q1:.2f}" y="{y-8}" width="{q3-q1:.2f}" height="16" fill="{c}"/>')
        path([(mid,y-8),(mid,y+8)],'#FFFFFF',3)
        text(920,y+5,f'{stats[2]:.4f}',16,c,700,'end')
    path([(30,750),(930,750)],'#C8D8DD')
    text(30,776,'TRACE values use Tables A.3 and A.4. No published per-step traces were used for A or C.',16,GRAY)
    text(30,800,'Overlap is averaged over intersecting pairs within each scene, then equally across scenes.',16,GRAY)
    finish(16)

parts=[]
emit=parts.append
scenes=source('scenes.csv')
contacts=source('contacts.csv')
curves=source('curves.csv')
assert len(scenes)==260 and len(contacts)==800 and len(curves)==1200
scaling()
comparisons()
