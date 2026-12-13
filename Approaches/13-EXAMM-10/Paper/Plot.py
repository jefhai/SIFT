"""Write the rollout and energy curves from the saved scores with Pillow."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

paper = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('run', type=Path)
folder = parser.parse_args().run
prior = paper.parents[1] / '12-EXAMM-9' / 'Paper' / 'Results'
scale = 3
img = Image.new('RGB', (scale * 960, scale * 736), 'white')
draw = ImageDraw.Draw(img)
ink, muted, rule = '#11273D', '#445D73', '#DCE4EC'
current, graph, truth = '#B8342D', '#134E9B', '#007462'


def label(x, y, text, size=14, bold=False, fill=ink, anchor='lm'):
    try:
        font = ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf', size * scale)
    except OSError:
        font = ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf', size * scale)
    draw.text((scale*x, scale*y), text, font=font, anchor=anchor, fill=fill)


def path(points, color, width=1):
    draw.line([(scale*x, scale*y) for x, y in points], fill=color,
              width=round(scale*width), joint='curve')



models=['DEM','MPM','Hybrid']
colors=['#19766b','#aa5311','#5742ac']
def section(x,y,text,series,kind):
    label(x,y-27,text,size=16,bold=True)
    w,h=369,166
    hi=max(np.max(a) for a,c in series)
    tick=(np.ceil(hi/.15)*.05 if kind=='position' else np.ceil(hi*4/3)*.25)
    top=3*tick
    for i in range(4):
        yy=y+h-i*h/3
        path([(x,yy),(x+w,yy)],rule)
        label(x-9,yy,f'{tick*i:.2f}',size=13,fill=muted,anchor='rm')
        xx=x+i*w/3
        label(xx,y+h+16,str(100*i),size=13,fill=muted,anchor='mm')
    for a,col in series:
        path([(x+w*(i+1)/300,y+h*(1-v/top)) for i,v in enumerate(a)],col,2.2)

label(32,33,'EXAMM - 10 on the Sand test trajectories',size=25,bold=True)
label(32,65,'One prediction every 2.5 ms, starting from two reference frames. Lower position error is better.',size=16,fill=muted)
for x,name,col in zip([35,198,350,544,757],['DEM only','MPM only','Hybrid','EXAMM - 9','Reference'],colors+['#778a99','#202b3d']):
    path([(x,103),(x+27,103)],col,3)
    label(x+34,103,name,size=15,bold=True,fill=col)
for d,y in [(2,166),(3,425)]:
    def get(base):
        return np.genfromtxt(base/f'Frozen-{d}'/'curves.csv',delimiter=',',names=True)
    b=get(prior)
    data=[get(folder/m) for m in models]
    for a in data:assert len(a)==300 and np.array_equal(a['ke_ref_mean'],b['ke_ref_mean'])
    label0='30 scenes' if d==2 else '100 scenes'
    section(80,y,f'{d}D   Position RMSE   ·   {label0}',[(b['rmse_mean'],'#778a99')]+[(a['rmse_mean'],c) for a,c in zip(data,colors)],'position')
    section(549,y,f'{d}D   Normalized kinetic energy',[(a['ke_sim_mean'],c) for a,c in zip(data,colors)]+[(b['ke_ref_mean'],'#202b3d')],'energy')
path([(33,636),(922,636)],rule)
label(33,661,'Each point averages whole test scenes. Energy is relative to each reference trajectory’s peak.',size=15,fill=muted)
label(33,686,'EXAMM - 9 used a different internal step duration. Its position error is included for historical context.',size=15,fill=muted)
label(33,711,'The black curve is the MPM reference. Published TRACE aggregate errors appear in the table.',size=15,fill=muted)
img.resize((1920,1472),Image.Resampling.LANCZOS).save(folder/'Transfer.png',optimize=True)
