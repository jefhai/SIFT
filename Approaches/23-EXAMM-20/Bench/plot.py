"""Compare the measured pile errors with the unchanged thresholds."""
from pathlib import Path
from html import escape
import sys

root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'Results'
def values(p):
    rows={}
    for line in p.read_text().splitlines():
        status,key,parts=[part.strip() for part in line.split('|')]
        rows[key]=[float(x) for x in parts.split('<=')]
    return rows

before=values(root/'Development/uniform-checks.txt')
after=values(root/'20fast/checks.txt')
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="636" viewBox="0 0 1020 636" role="img" aria-labelledby="title">',
     '<title id="title">EXAMM-20 pile error relative to each acceptance limit</title>',
     '<rect width="1020" height="636" rx="18" fill="#f7f8f5"/>',
     '<g font-family="Segoe UI, Arial, sans-serif" fill="#162f39">']
def text(x,y,s,size=15,style=''):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" {style}>{escape(s)}</text>')
def bar(x,y,w,c,h=7):
    svg.append(f'<rect x="{x}" y="{y}" width="{w:.3f}" height="{h}" rx="3" fill="{c}"/>')
teal='#00786d'
gray='#a3b2bf'
red='#b94125'
text(38,44,'EXAMM-20   /   Pile and pour accuracy',27,'font-weight="650"')
text(38,73,'Each bar is divided by its error limit. Shorter is better. The dashed line marks the pass threshold.',16)
bar(39,98,22,gray)
text(70,107,'First 420 Hz solver')
bar(257,98,22,teal)
text(288,107,'Refitted solver with release substeps')
bar(627,98,22,red)
text(658,107,'Still outside limit')
text(38,150,'MEASURE',13,'font-weight="bold"')
for x,s in [(781,'First'),(877,'Refit'),(972,'Limit')]:
    text(x,150,s,14,'text-anchor="end" font-weight="600"')
for k in range(5):
    x=300+k*99
    text(x,150,str(k)+'×',13,'text-anchor="middle"')
    svg.append(f'<path d="M{x} 156 V571" stroke="{teal if k==1 else "#dce2e4"}" stroke-dasharray="4,4"/>')
i=0
for field in ['cone slope error (deg)','cone top99 error (%)','cone last-second RMS drift (mm)','pour r90 error (%)','pour top99 error (%)','pour last-second RMS drift (mm)']:
    for surface in ['bare','mat']:
        key=surface+' '+field
        x,limit=before[key]
        y,cap=after[key]
        assert cap==limit
        base=178+i*34
        label=key.replace('last-second RMS drift','drift').replace('error ','').replace('top99','height').replace('r90','radius').replace('deg','°').capitalize()
        text(38,base+3,label)
        bar(300,base-10,x*99/limit,gray)
        col=teal if y<=limit else red
        bar(300,base-1,y*99/limit,col)
        nd=3 if limit<1 else 2
        text(781,base+4,f'{x:.{nd}f}',15,'text-anchor="end"')
        text(877,base+4,f'{y:.{nd}f}',15,f'text-anchor="end" fill="{col}" font-weight="600"')
        text(972,base+4,f'{limit:g}',15,'text-anchor="end"')
        i+=1
text(38,607,'7,557-grain cones and 5,043-grain pours. The separate 300,000-grain auger test measures speed and contact loss.',15)
svg.append('</g></svg>')
(root/'Correction.svg').write_text('\n'.join(svg)+'\n',encoding='utf8')
