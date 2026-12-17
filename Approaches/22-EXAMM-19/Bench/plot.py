"""Draw the paired, equal-work comparison directly from the raw frame data."""
import csv,json
from html import escape
from statistics import mean

def chart(folder,audit,passed,regression):
    fixed=json.loads((folder/'fixed-frames.json').read_text())['rows']
    with (folder/'windows.csv').open(encoding='utf-8-sig') as f:windows=list(csv.DictReader(f))
    scores=[audit[str(v)] for v in [18,19]]
    old,new=scores
    ink='#112d40'
    sub='#496579'
    colors=('#869aaa','#007a79')
    warn='#a9401d'
    doc=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="646" viewBox="0 0 1200 646" role="img" aria-labelledby="title desc">',
         '<title id="title">SIFT • EXAMM-18 and EXAMM-19</title>',
         '<desc id="desc">Paired frame rates and per-response errors. The linked tables give raw measurements and repeatability.</desc>',
         '<rect width="1200" height="646" fill="#f2f6fa"/>',
         '<g font-family="Segoe UI,Arial,sans-serif" style="font-variant-numeric:tabular-nums">']
    def txt(x,y,s,size=17,weight=400,fill=ink,anchor='start'):
        doc.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{fill}" font-size="{size}" font-weight="{weight}">{escape(s)}</text>')
    def rect(x,y,w,h,c,r=4):
        doc.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" rx="{r}" fill="{c}"/>')
    txt(36,44,'SIFT    /    EXAMM-19',26,700)
    txt(36,74,'Auger at 150 RPM   ·   20 physics ticks per frame   ·   1366 × 768   ·   RTX 5070 Ti',17,400,sub)
    for i,c in enumerate(colors):
        rect(892+142*i,35,16,16,c)
        txt(915+142*i,50,'EXAMM-'+str(i+18),17,600)
    for x in [28,610]:rect(x,103,562,390,'white',14)
    txt(49,141,'Rendered FPS',23,700)
    txt(49,169,'Higher is better. Each bar starts at zero.',16,400,sub)
    txt(632,141,'Contact error',23,700)
    txt(632,169,'Lower is better. EXAMM-18 sets 100% on each row.',16,400,sub)
    def bars(x,y,name,a,b,maxval,rate):
        txt(x,y,name,17,600)
        for j,v in enumerate((a,b)):
            w=204*v/maxval
            rect(x+137,y-21+17*j,w,12,colors[j],3)
            txt(x+422,y-9+18*j,f'{v:.2f}' if rate else f'{v:.5f}',15,600,ink,'end')
        change=100*(b/a-1)
        good=(change>=0)==rate
        txt(x+520,y,f'{change:+.1f}%',18,700,colors[1] if good else warn,'end')
    for j,(platform,n) in enumerate([('Win',120000),('Win',300000),('Web',120000),('Web',300000)]):
        data=windows if platform=='Win' else fixed
        def fps(v):
            trials=[r for r in data if int(r['model'])==v and int(r['count'])==n]
            assert len(trials)==2
            return 80/sum(float(r['seconds']) for r in trials)
        bars(49,229+j*70,f'{platform} · {n//1000}k',fps(18),fps(19),100,True)
    for j,label in enumerate(['Sliding','Rolling','Rebound','Recovery']):
        bars(632,229+j*70,label,old[j],new[j],old[j],False)
    rect(28,514,1144,108,ink,12)
    ratio=mean(b/a for a,b in zip(old,new))
    pooled=(sum(v*v for v in new)/sum(v*v for v in old))**.5
    txt(50,552,f'Mean relative RMSE   {100*(ratio-1):+.1f}%       Pooled RMSE   {100*(pooled-1):+.2f}%       Sample   5,000 histories',20,600,'white')
    txt(50,592,f'EXAMM-19 passed {passed[19]}/22 full checks and {40-regression[19]}/40 repeated geometry checks. See the DEM table for individual errors.',17,400,'#cee2ed')
    doc.append('</g></svg>')
    (folder/'Comparison.svg').write_text('\n'.join(doc)+'\n',encoding='utf8')
