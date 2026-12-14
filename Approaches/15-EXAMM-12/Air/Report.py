"""Aggregate the release fixtures and compare the earlier fixed-ID captures."""
import csv,hashlib,math,sys
from pathlib import Path
from statistics import fmean

here=Path(__file__).resolve().parent
archive=here/'Results'
prior=here.parents[1]/'14-EXAMM-11'/'Air'/'Results'
A,B='EXAMM11','EXAMM12'
def read(file):
    with file.open(newline='') as f:return list(csv.DictReader(f))
def write(file,rows):
    with (archive/file).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def collect(run,assets):
    archive.mkdir(exist_ok=True)
    evidence=[]
    for folder in ('Cold','Long'):
        for tag in ('cold','drops','tail'):
            rows=read(run/folder/(tag+'.csv'))
            if folder=='Cold':
                rows=[r for r in read(prior/(tag+'.csv')) if r['model']==A]+rows
            write(folder+'-'+tag+'.csv',rows)
        for label in (['15-EXAMM-12'] if folder=='Cold' else ['14-EXAMM-11','15-EXAMM-12']):
            for p in sorted((run/folder/label).iterdir()):
                if p.suffix.lower() not in ('.bin','.dll','.cso'):continue
                key=digest(p)
                if p.name!='Bed.bin': assert digest(assets/label/p.name)==key
                evidence.append(dict(file=p.relative_to(run).as_posix(),sha256=key))
    assert digest(run/'Long/14-EXAMM-11/Bed.bin')==digest(run/'Long/15-EXAMM-12/Bed.bin')
    evidence.append(dict(file='Original/02-Grain/Bed.bin',sha256=digest(assets/'02-Grain/Bed.bin')))
    write('manifest.csv',evidence)
    for tag in ('support','windows','capture'):
        data=[]
        if tag!='capture':data.extend(r for r in read(prior/(tag+'.csv')) if r['model']==A)
        for slats,path in [(12,'Withdraw'),(21,'Shake')]:
            assert (run/path/'complete.txt').is_file()
            base=run/path/B if tag=='capture' else run/path
            for row in read(base/(tag+'.csv')):
                if tag=='capture':assert int(row.pop('slats'))==slats
                data.append(dict(slats=str(slats),**row))
        write(tag+'.csv',data)
    # Preserve individual cases of detached grains even when none were observed.
    for path in ('Withdraw','Shake'):
        (archive/(path+'-frozen.csv')).write_bytes((run/path/'frozen.csv').read_bytes())

def check(folder):
    rows=read(archive/(folder+'-drops.csv'))
    aggregate=read(archive/(folder+'-cold.csv'))
    tails=read(archive/(folder+'-tail.csv'))
    n=352 if folder=='Cold' else 804
    assert len(rows)==8*n and len(aggregate)==8 and len(tails)==2*n
    ids={}
    metrics=[]
    for model in (A,B):
        for frame in (3,6,18,60):
            sub=[r for r in rows if r['model']==model and int(r['frame'])==frame]
            assert len(sub)==n and len({r['id'] for r in sub})==n
            this={r['id']:tuple(float(r[k]) for k in ('x0_mm','y0_mm','z0_mm','r_mm','height_mm','index')) for r in sub}
            if not ids:ids=this
            assert this==ids
            for r in sub:
                assert math.isclose(float(r['y0_mm'])-float(r['y_mm']),float(r['drop_mm']),abs_tol=2e-7)
                assert int(r['suspended'])==int(int(r['above_bed_all']) and float(r['max_motion_um'])<=50.)
                assert math.isclose(float(r['reference_drop_mm']),.5*9806.65*(frame/60)**2,rel_tol=1e-9)
            summary,=[r for r in aggregate if r['model']==model and int(r['frame'])==frame]
            assert int(summary['suspended'])==sum(int(r['suspended']) for r in sub)
            def stats(pop):
                base=[r for r in pop if int(r['pre_impact'])]
                assert base
                e=[float(r['drop_mm'])-float(r['reference_drop_mm']) for r in base]
                return dict(count=len(e),rmse_mm=math.sqrt(fmean(v*v for v in e)),worst_mm=max(map(abs,e)),
                    mean_drop_mm=fmean(float(r['drop_mm']) for r in base),lateral_rms_mm=math.sqrt(fmean(
                    (float(r['x_mm'])-float(r['x0_mm']))**2+(float(r['z_mm'])-float(r['z0_mm']))**2 for r in base)))
            if frame not in (3,6):continue
            assert math.isclose(stats(sub)['rmse_mm'],float(summary['pre_impact_rmse_mm']),abs_tol=2e-7)
            groups={'All':sub}
            if folder=='Cold':
                for shape in ('raft','stack','single'):
                    groups[shape]=[r for r in sub if r['shape']==shape]
                groups['Top 5']=[r for r in groups['stack'] if int(r['index'])==4]
            else:
                depth=lambda r:int(r['replica'])//10
                groups['2-18']=[r for r in sub if depth(r)<=18]
                for n0 in (2,5,8,12,18,22):
                    group=[r for r in sub if depth(r)==n0]
                    assert len(group)==12*n0
                    groups[str(n0)]=group
                    groups['Top '+str(n0)]=[r for r in group if int(r['index'])==n0-1]
            for name,pop in groups.items():
                metrics.append(dict(fixture=folder,model=model,frame=frame,group=name,**stats(pop)))
    return metrics

def validate():
    rows=read(archive/'support.csv')
    for r in rows:assert sum(int(r[k]) for k in ('tray_connected','tool_only','detached'))==1850398
    windows=read(archive/'windows.csv')
    assert len(rows)==76 and len(windows)==12
    for model in (A,B):
        for slats in ('12','21'):
            states=[r for r in rows if r['model']==model and r['slats']==slats]
            assert [int(r['frame']) for r in states]==[90,93,96,99,102,108,114,120,123,165,183,222,258,306,354,384,414,444,474]
            sub=[r for r in windows if r['model']==model and r['slats']==slats]
            assert [(int(r['motion_samples']),int(r['support_samples'])) for r in sub]==[(10,4),(22,5),(121,5)]
            for r in sub:
                assert int(r['seed_detached'])+int(r['initially_connected'])==int(r['frozen_detached'])
    return windows

def levels():
    rows=read(archive/'Long-drops.csv')
    detail=[]
    for who in (A,B):
        for frame in (3,6):
            observed=[r for r in rows if r['model']==who and int(r['frame'])==frame]
            for depth in (2,5,8,12,18,22):
                group=[r for r in observed if int(r['replica'])//10==depth]
                for index in range(depth):
                    subset=[r for r in group if int(r['index'])==index]
                    assert len(subset)==12
                    detail.append(dict(model=who,frame=frame,depth=depth,level=index+1,count=len(subset),
                        mean_drop_mm=fmean(float(r['drop_mm']) for r in subset),
                        suspended=sum(int(r['suspended']) for r in subset)))
    write('levels.csv',detail)
    return detail

def chart(metrics):
    # Paired bars use a common axis with numeric labels for small errors.
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 546" width="900" height="546" role="img" aria-labelledby="releaseTitle">',
        '<title id="releaseTitle">Vertical position errors by stack depth after 100 milliseconds</title>',
        '<rect width="900" height="546" rx="14" fill="#f7f9fc"/>',
        '<g font-family="Segoe UI,Arial,sans-serif" fill="#122942">']
    def label(x,y,s,size=16,color='#122942',weight=400,anchor='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{s}</text>')
    label(32,36,'SIFT   /   RELEASE FROM REST',14,'#516883',700)
    label(32,74,'Vertical error after 100 ms',30,weight=700)
    label(32,103,'RMSE in mm across every level of 12 columns at each depth. Lower is better.',17)
    colors=['#4c647f','#007569']
    label(32,153,'Stack depth',16,weight=700)
    label(683,153,'EXAMM - 11',15,colors[0],700)
    label(791,153,'EXAMM - 12',15,colors[1],700)
    table={(r['model'],r['group']):r['rmse_mm'] for r in metrics if r['fixture']=='Long' and r['frame']==6}
    depths=(2,5,8,12,18,22)
    limit=4*math.ceil(max(table[m,str(n)] for m in (A,B) for n in depths)/4)
    svg.append('<rect x="20" y="429" width="860" height="50" rx="6" fill="#f9ead4"/>')
    for i in range(5):
        x=155+i*125
        label(x,153,f'{limit*i/4:g}',14,'#516883',anchor='middle')
        svg.append(f'<path d="M{x} 163 V478" stroke="#d7dfe9" stroke-width="1"/>')
    for j,n in enumerate(depths):
        y=192+52*j
        label(32,y+5,f'{n} grains',17,weight=600)
        for i,m in enumerate([A,B]):
            v=table[m,str(n)]
            svg.append(f'<rect x="155" y="{y-14+i*16}" width="{500*v/limit:.3f}" height="12" rx="1" fill="{colors[i]}"/>')
            label(731+108*i,y+6,f'{v:.3f}',17,colors[i],700,'middle')
    label(32,510,'The 22-grain columns exceed the maximum training depth of 18.',16,'#854c19',600)
    label(32,533,'Full bed with 1,850,398 IDs. The reference is drag-free fall before impact.',14,'#516883')
    svg.append('</g></svg>')
    (archive/'Columns.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
def report(metrics,windows):
    data={(r['fixture'],r['model'],r['frame'],r['group']):r for r in metrics}
    def m(label,who,k,group,key='rmse_mm'):
        return data[label,who,k,group][key]
    def pair(name,n,frame):
        return f"{m(name,A,frame,n):.3f} | {m(name,B,frame,n):.3f}"
    lines=['# Full-bed release and withdrawal',
        '', '[Methods](../README.md) · [Recomputed errors](errors.csv) · [Binary hashes](manifest.csv)',
        '', '## Original release fixture',
        '', 'Each run relocates the same 352 grain IDs. EXAMM - 11 uses its archived observations. Vertical position errors use only pre-impact IDs. The free-fall distance is 12.258 mm after 50 ms and 49.033 mm after 100 ms.',
        '', '| Time | Eligible IDs | EXAMM - 11 RMSE (mm) | EXAMM - 12 RMSE (mm) |',
        '|---|---:|---:|---:|']
    for f in (3,6):
        lines.append(f"| {f*1000//60} ms | {m('Cold',B,f,'All','count')} | {pair('Cold','All',f)} |")
    lines+=['',f"The fifth grain in each eligible stack fell a mean of {m('Cold',A,6,'Top 5','mean_drop_mm'):.3f} mm in version 11 and {m('Cold',B,6,'Top 5','mean_drop_mm'):.3f} mm in version 12. The corresponding lateral RMS motion of raft grains was {m('Cold',A,6,'raft','lateral_rms_mm'):.3f} and {m('Cold',B,6,'raft','lateral_rms_mm'):.3f} mm.",
        '', '[Cold starts](Cold-cold.csv) · [Positions](Cold-drops.csv) · [Last 100 ms](Cold-tail.csv)',
        '', '## Longer columns', '', '![Vertical error by column depth](Columns.svg)',
        '', 'Both solvers ran on the same 804 relocated IDs. The first five depths span the fitted range. Depth 22 tests extrapolation. The grouped rows weight every grain equally. The final two columns isolate the top level.',
        '', '| Depth | IDs | 11 RMSE (mm) | 12 RMSE (mm) | 11 top drop (mm) | 12 top drop (mm) |',
        '|---|---:|---:|---:|---:|---:|']
    for depth in ('2','5','8','12','18','22','2-18','All'):
        tail=' | '.join(f"{m('Long',model,6,'Top '+depth,'mean_drop_mm'):.3f}" for model in (A,B)) if depth.isdigit() else '— | —'
        lines.append(f"| {depth} | {m('Long',B,6,depth,'count')} | {pair('Long',depth,6)} | {tail} |")
    detail=levels()
    def at(level):
        return next(r['mean_drop_mm'] for r in detail if r['model']==B and r['frame']==6 and r['depth']==22 and r['level']==level)
    lines+=['',f'**The limit appears at level 19.** In the 22-grain columns the mean fall after 100 ms was {at(18):.3f} mm at level 18 and {at(19):.3f} mm at level 19 in EXAMM - 12. The upper two levels of every 22-grain stack were still stationary at 50 ms in both versions. At 400 Hz that observation comes after 20 updates. The release signal can travel only one link per update in these stacks.',
        '', '[Cold starts](Long-cold.csv) · [Positions](Long-drops.csv) · [Every level](levels.csv) · [Last 100 ms](Long-tail.csv)',
        '', '## Stationary IDs above the initial bed',
        '', 'The first four counts require an ID to stay within 50 µm of its initial position through the indicated time and at least 5 mm above the initial bed. The final column starts a fresh motion check from 900 ms to 1 s. Material can pile up after impact. This height screen alone cannot distinguish support from suspension.',
        '', '| Set | Solver | 50 ms | 100 ms | 300 ms | 1 s | Late flags |','|---|---|---:|---:|---:|---:|---:|']
    for case in ('Cold','Long'):
        rows=read(archive/(case+'-cold.csv'))
        tail=read(archive/(case+'-tail.csv'))
        for model in (A,B):
            numbers=' | '.join(str(r['suspended']) for r in rows if r['model']==model)
            late=sum(int(r['still_last100']) for r in tail if r['model']==model)
            lines.append(f"| {case} | EXAMM - {model[-2:]} | {numbers} | {late} |")
    lines+=['', '## Lift, hold and tool withdrawal',
        '', 'An ID must stay disconnected from tray and tool at every graph sample and within 50 µm of its starting location at every sampled frame. The final column lists all disconnected grains at the last instant, including moving grains.',
        '', '| Slats | Solver | Lift | Hold | After withdrawal | Detached at end |','|---:|---|---:|---:|---:|---:|']
    for slats in ('12','21'):
        for model in (A,B):
            row=' | '.join(r['frozen_detached'] for r in windows if r['slats']==slats and r['model']==model)
            final,=[r for r in read(archive/'support.csv') if r['slats']==slats and r['model']==model and r['frame']=='474']
            lines.append(f"| {slats} | EXAMM - {model[-2:]} | {row} | {final['detached']} |")
    lines+=['', '[Observation windows](windows.csv) · [Support graphs](support.csv) · [EXAMM - 12 poses](capture.csv)',
        '', 'Each configuration has one run. The release model and the other learned contact functions changed together. A direct comparison cannot attribute all observed changes to a single component.']
    (archive/'Report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

if __name__=='__main__':
    if len(sys.argv)==3:collect(Path(sys.argv[1]),Path(sys.argv[2]))
    elif len(sys.argv)!=1:raise SystemExit("Report.py [RUN_ROOT APPROACHES]")
    metrics=check('Cold')+check('Long')
    windows=validate()
    write('errors.csv',metrics)
    chart(metrics)
    report(metrics,windows)
    print('Verified release and withdrawal')
