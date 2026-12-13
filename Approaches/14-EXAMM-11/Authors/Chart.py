"""Make an appendix comparison and a separate chart from the checkpoint replays."""
from pathlib import Path
import csv,math
from statistics import mean
from PIL import Image,ImageDraw,ImageFont
root=Path(__file__).resolve().parent/'Results'
def read(name):
    with (root/name).open() as f:return list(csv.DictReader(f))
scale=2
ink='#132940';muted='#4c6475';teal='#02786e';amber='#b04a1b';pale='#d5e0e7'
def init(title,subtitle):
    global im,draw
    im=Image.new('RGB',(1440*scale,740*scale),'#f6f9fb')
    draw=ImageDraw.Draw(im)
    text(54,52,title,34,ink,True)
    text(54,102,subtitle,21,muted)
def text(x,y,s,size,color=ink,bold=False,anchor='lm'):
    choices=['segoeuib.ttf' if bold else 'segoeui.ttf','DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf']
    for name in choices:
        try:
            font=ImageFont.truetype(name,int(size*scale))
            break
        except OSError:pass
    else:raise FileNotFoundError(choices)
    xy=(int(x*scale),int(y*scale))
    a,b,c,d=draw.textbbox(xy,s,font=font,anchor=anchor)
    assert 0<=a<c<im.width and 0<=b<d<im.height
    draw.text(xy,s,fill=color,font=font,anchor=anchor)
def line(points,color=pale,width=1):
    draw.line([(round(x*scale),round(y*scale)) for x,y in points],fill=color,width=int(scale*width))
def save(file):
    im.resize((1440,740),Image.Resampling.LANCZOS).save(root/file)
def paper():
    rows=read('appendix.csv')
    init('Sand trajectories  /  EXAMM - 11 Relay and published TRACE',
         'Each dot pairs one test scene by its published index. Smaller position errors are better for both models.')
    for d,left in [(2,54),(3,758)]:
        s=[r for r in rows if int(r['dim'])==d]
        xx=[float(r['appendix']) for r in s];yy=[float(r['relay']) for r in s]
        wins=sum(a<b-.00005 for a,b in zip(yy,xx))
        top=math.ceil(max(xx+yy)*10.2)/10.
        x=lambda t:left+77+t/top*500
        y=lambda t:578-t/top*327
        text(left,166,f'{d}D   /   {len(s)} trajectories',25,ink,True)
        text(left,209,f'Mean RMSE     TRACE {mean(xx):.4f} m     Relay {mean(yy):.4f} m',20,muted)
        for tick in range(5):
            t=top*tick/4
            line([(x(0),y(t)),(x(top),y(t))])
            line([(x(t),y(0)),(x(t),y(top))])
            text(x(0)-12,y(t),f'{t:.3f}',15,muted,False,'rm')
            text(x(t),601,f'{t:.3f}',15,muted,False,'mm')
        line([(x(0),y(0)),(x(top),y(top))],muted,2)
        for a,b in zip(xx,yy):
            X=x(a)*scale;Y=y(b)*scale;t=5.6*scale
            draw.ellipse((X-t,Y-t,X+t,Y+t),fill=teal if b<a else amber,outline='white',width=2)
        text(left,640,f'Relay lower on {wins} of {len(s)}',21,teal,True)
        text(left+580,640,f'TRACE lower on {len(s)-wins} of {len(s)}',21,amber,True,'rm')
    line([(54,674),(1386,674)])
    text(54,704,'Horizontal axis    Published TRACE (m)       Vertical axis    Relay (m)       Diagonal    Equal errors       Source    TRACE v2, Tables A.3 and A.4',18,muted)
    save('Appendix.png')
def measured():
    rows=read('checkpoint.csv')
    init('Released TRACE weights  /  local replays against EXAMM - 11 Relay',
         'Mean position RMSE over 300 predicted steps plus the shared starting position. Lower is better.')
    for d,left in [(2,54),(3,762)]:
        s=[r for r in rows if int(r['dim'])==d]
        text(left,176,'2D   /   all 30 test scenes' if d==2 else '3D   /   scene 71 only',27,ink,True)
        text(left,217,'Each scene has equal weight.' if d==2 else 'Smallest test scene, 4,975 particles.',20,muted)
        for j,(tag,label,color) in enumerate([('trace','TRACE checkpoint',amber),('relay','EXAMM - 11 Relay',teal)]):
            value=mean(float(r[tag]) for r in s)
            y=282+j*126
            text(left,y,label,22,color,True)
            text(left+595,y,f'{value:.5f} m',23,ink,True,'rm')
            line([(left,y+48),(left+595,y+48)],pale,32)
            assert value<.20
            line([(left,y+48),(left+595*value/.20,y+48)],color,32)
        for j in range(5):text(left+595*j/4,521,f'{j*.05:.2f}',17,muted,False,'mm')
        line([(left,558),(left+595,558)])
        a,b=[mean(float(r[tag]) for r in s) for tag in ('trace_velocity','relay_velocity')]
        text(left,594,'Mean velocity RMSE',20,muted)
        text(left,638,f'TRACE   {a:.3f} m/s',22,amber,True)
        text(left+595,638,f'Relay   {b:.3f} m/s',22,teal,True,'rm')
    line([(54,674),(1386,674)])
    text(54,704,'The single 3D result cannot estimate performance across all 100 scenes. Both comparisons use the released Sand model for that dimension.',18,muted)
    save('Checkpoint.png')
if __name__=='__main__':
    paper()
    if (root/'checkpoint.csv').exists():measured()
