"""Write the rollout and energy curves from the saved scores with Pillow."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

paper = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('run', type=Path)
folder = parser.parse_args().run
digest = json.loads((folder / 'Provenance.json').read_text())['sha256']['Train/motion.json']
checkpoint = {'f74638d0':'Fit', 'fdd06f02':'Constraints'}.get(digest[:8], digest[:8])
prior = paper.parents[1] / '10-EXAMM-7' / 'Results' / 'Sand'
scale = 3
img = Image.new('RGB', (scale * 960, scale * 671), 'white')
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


def panel(x, y, title, v, reference, color, tick):
    w, h = 365, 147
    label(x, y-24, title, size=16, bold=True)
    bound = 3*tick
    if max(v.max(),reference.max()) > bound:
        tick = np.ceil(max(v.max(),reference.max())*10/3)/10
        bound = 3*tick
    for i in range(4):
        yy = y+h-i*h/3
        path([(x, yy), (x+w, yy)], rule)
        label(x-9, yy, f'{tick*i:g}', fill=muted, anchor='rm')
        xx = x+i*w/3
        label(xx, y+h+16, f'{100*i}', fill=muted, anchor='mm')
    for values, col in [(reference, color), (v, current)]:
        path([(x+w*(k+1)/300, y+h-h*value/bound) for k,value in enumerate(values)],col,2.4)
    peak = v.argmax()
    xx, yy = x+w*(peak+1)/300, y+h-h*v[peak]/bound
    draw.ellipse(tuple(scale*q for q in (xx-3,yy-3,xx+3,yy+3)), fill=current)
    label(min(xx+11,x+w-132), max(y+10,yy-12),
          f'{v[peak]:.3f} at step {peak+1}', size=14, bold=True, fill=current)


label(34,30,'Sand transfer across 300 predictions',size=24,bold=True)
label(34,60,'Each point averages 30 trajectories in 2D or 100 in 3D. The horizontal axis counts dataset steps.',size=16,fill=muted)
for x, text, col in [(34,'EXAMM - 8 '+checkpoint,current),(285,'EXAMM - 7 Graph',graph),(535,'Sand reference',truth)]:
    path([(x,93),(x+26,93)],col,3)
    label(x+34,93,text,size=15,bold=True,fill=col)
for dim,y in [(2,157),(3,397)]:
    a = np.genfromtxt(folder / f'Frozen-{dim}' / 'curves.csv', delimiter=',', names=True)
    b = np.genfromtxt(prior / f'Graph-{dim}' / 'curves.csv', delimiter=',', names=True)
    assert np.array_equal(a['ke_ref_mean'],b['ke_ref_mean']) and len(a)==300
    panel(81,y,f'{dim}D   Position RMSE',a['rmse_mean'],b['rmse_mean'],graph,.15)
    panel(552,y,f'{dim}D   Normalized kinetic energy',a['ke_sim_mean'],a['ke_ref_mean'],truth,1 if dim==2 else 2)
path([(34,595),(925,595)],rule)
label(34,618,'Errors use dataset coordinates. Kinetic energy is divided by the peak reference energy of each trajectory.',size=15,fill=muted)
label(34,644,'One learned 120 Hz interval predicts one 400 Hz dataset step. The model receives only the two initial frames.',size=15,fill=muted)
img.resize((1920,1342),Image.Resampling.LANCZOS).save(folder/'Transfer.png',optimize=True)
