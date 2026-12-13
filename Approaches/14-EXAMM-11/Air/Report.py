"""Audit and archive suspended-grain measurements. Standard-library Python 3.10+."""
import argparse
import csv
import hashlib
from html import escape
from math import sqrt
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree

BASE = Path(__file__).resolve().parent
LABELS = {'EXAMM9':'EXAMM - 9','EXAMM10':'EXAMM - 10 DEM','EXAMM11':'EXAMM - 11'}
COLORS = {'EXAMM9':'#215C95','EXAMM10':'#813DA0','EXAMM11':'#007069'}
FRAMES = [3,6,18,60]
STROKE = [90,93,96,99,102,108,114,120,123,165,183,222,258,306,354,384,414,444,474]
FIELDS = ('cold','drops','tail','windows','support','frozen','manifest')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(file):
    with file.open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def save(file, rows, fields=None):
    with file.open('w', newline='', encoding='utf8') as f:
        writer = csv.DictWriter(f, fields or list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def merge(src):
    result = {key:[] for key in FIELDS}
    baseline='ColdTailPrior' if (src/'ColdTailPrior'/'tail.csv').is_file() else 'ColdPrior'
    for name in (baseline,'ColdNew'):
        path = src/name
        if name=='ColdNew' and not (path/'cold.csv').is_file():
            continue
        for key in ('cold','drops','tail'):
            result[key].extend(read(path/(key+'.csv')))
        for directory in path.iterdir():
            if not directory.is_dir():
                continue
            for p in sorted(directory.rglob('*')):
                if p.is_file() and p.suffix.lower() in ('.bin','.dll','.cso'):
                    result['manifest'].append(dict(file=p.relative_to(path).as_posix(),bytes=p.stat().st_size,
                        sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    for name,slats in [('Baseline',12),('ShakePrior',21),('New',12),('ShakeNew',21)]:
        path=src/name
        if name in ('New','ShakeNew') and not (path/'windows.csv').is_file():
            continue
        require((path/'shake.txt').exists()==(slats==21), 'Wrong stroke type in '+name)
        for key in ('windows','support','frozen'):
            result[key].extend(dict(slats=slats,**r) for r in read(path/(key+'.csv')))
    return result


def verify_cold(data):
    rows,tracks=data['cold'],data['drops']
    names = [m for m in LABELS if any(r['model']==m for r in rows)]
    require(len(names)>=2 and len(rows)==4*len(names), 'Missing cold-start trial')
    require(len(tracks)==352*4*len(names), 'Missing injected grain records')
    tail={(v['model'],v['id']):v for v in data['tail']}
    require(len(tail)==len(data['tail'])==352*len(names),'Incomplete or duplicate final-window records')
    hashes = [r['sha256'] for r in data['manifest'] if r['file'].endswith('/Bed.bin')]
    require(len(hashes)==len(names) and len(set(hashes))==1, 'Mismatched injected beds')
    summary={(r['model'],int(r['frame'])):r for r in rows}
    groups={}
    for r in tracks:
        groups.setdefault((r['model'],int(r['frame'])),[]).append(r)
    seed=None
    heights=[]
    for m in names:
        for f in FRAMES:
            group=groups[m,f]
            r=summary[m,f]
            require(len(group)==352 and len({v['id'] for v in group})==352, 'Missing or duplicate ID')
            identity=[tuple(v[k] for k in ('id','height_mm','shape','replica','index','x0_mm','y0_mm','z0_mm','r_mm'))
                      for v in group]
            if seed is None:
                seed=identity
            require(identity==seed,'Different groups, starting positions or radii')
            ref=1000*.5*9.80665*(f/60)**2
            for v in group:
                require(abs(float(v['seconds'])-f/60)<1e-9 and
                        abs(float(v['drop_mm'])-(float(v['y0_mm'])-float(v['y_mm'])))<1e-7 and
                        abs(float(v['reference_drop_mm'])-ref)<1e-7,'Bad distance or time')
                require(int(v['pre_impact'])==(float(v['clearance0_mm'])>ref),'Pre-impact mask mismatch')
                require(int(v['suspended'])==(int(v['above_bed_all'])==1 and float(v['max_motion_um'])<=50),
                        'Suspension rule mismatch')
                if f==60:
                    last=tail[m,v['id']]
                    require(float(v['y_mm'])==float(last['y1000_mm']) and v['shape']==last['shape'] and
                            v['height_mm']==last['height_mm'],'Last-window ID or position mismatch')
                    require(int(last['still_last100'])==(int(last['clear_last100'])==1 and
                            float(last['max_drift_um'])<=50),'Late stall rule mismatch')
            for shape,key,count in [('single','singles',32),('raft','raft_members',160),('stack','stack_members',160)]:
                selected=[v for v in group if v['shape']==shape]
                require(len(selected)==count and sum(int(v['suspended']) for v in selected)==int(r[key]),
                        'Unexpected shape partition')
            valid=[float(v['drop_mm']) for v in group if int(v['pre_impact'])]
            require(len(valid)==int(r['pre_impact_ids'])=={3:352,6:264,18:0,60:0}[f], 'Wrong reference sample count')
            if valid:
                rms=sqrt(mean((v-ref)**2 for v in valid))
                require(abs(rms-float(r['pre_impact_rmse_mm']))<1e-6,'Incorrect pre-impact RMSE')
            require(sum(int(v['suspended']) for v in group)==int(r['suspended']) and
                    sum(int(v['above_bed_all']) for v in group)==int(r['above_bed_all']) and
                    abs(mean(float(v['drop_mm']) for v in group)-float(r['mean_drop_mm']))<1e-6,
                    'Inconsistent pooled statistics')
            for h in (80,120,210,380):
                a=[v for v in group if int(v['height_mm'])==h]
                require(len(a)==88,'Bad height count')
                heights.append(dict(model=m,height_mm=h,ms=round(f*1000/60),grains=len(a),
                    suspended=sum(int(v['suspended']) for v in a),
                    mean_drop_mm=mean(float(v['drop_mm']) for v in a),
                    free_reference_mm=ref if all(int(v['pre_impact']) for v in a) else ''))
    return names,summary,groups,heights


def verify_strokes(data):
    windows=data['windows']
    for slats in (12,21):
        for m in LABELS:
            samples=[r for r in data['support'] if int(r['slats'])==slats and r['model']==m]
            holds=[r for r in windows if int(r['slats'])==slats and r['model']==m]
            if m=='EXAMM11' and not samples and not holds:
                continue
            require([int(r['frame']) for r in samples]==STROKE, 'Missing support measurements')
            for r in samples:
                require(sum(int(r[k])for k in ('tray_connected','tool_only','detached'))==1850398,
                        'Support partition mismatch')
                require(0<=int(r['clear5'])<=int(r['detached']) and int(r['singletons'])<=int(r['components']),
                        'Bad component counts')
            require(len(holds)==3, 'Missing motion windows')
            for row,(start,end) in zip(holds,[(90,99),(102,123),(354,474)]):
                require((int(row['start']),int(row['end']))==(start,end) and int(row['motion_samples'])==end-start+1
                        and int(row['support_samples'])==sum(start<=k<=end for k in STROKE),'Window length mismatch')
                n=int(row['frozen_detached'])
                require(n==int(row['seed_detached'])+int(row['initially_connected']) and
                        0<=int(row['seed_detached_identical'])<=int(row['seed_detached']) and
                        0<=int(row['clear5_frozen'])<=int(row['clear2_frozen'])<=int(row['clear1_frozen'])<=n,
                        'Inconsistent detached-grain classification')


def flight_stats(names,groups):
    rows=[]
    for m in names:
        for f in (3,6):
            keep=[v for v in groups[m,f] if int(v['pre_impact'])]
            def sse(sample):
                return sum((float(r['drop_mm'])-float(r['reference_drop_mm']))**2 for r in sample)
            total=sse(keep)
            for label in ('single','raft','stack','stack_top'):
                sample=[v for v in keep if v['shape']==label or
                        (label=='stack_top' and v['shape']=='stack' and v['index']=='4')]
                lateral=[sqrt((float(v['x_mm'])-float(v['x0_mm']))**2+
                              (float(v['z_mm'])-float(v['z0_mm']))**2) for v in sample]
                rows.append(dict(model=m,ms=round(1000*f/60),subset=label,ids=len(sample),
                                 mean_drop_mm=mean(float(v['drop_mm']) for v in sample),
                                 vertical_rmse_mm=sqrt(sse(sample)/len(sample)),
                                 fraction_of_total_vertical_sse=sse(sample)/total if total>0 else 0,
                                 mean_lateral_mm=mean(lateral),max_lateral_mm=max(lateral)))
    return rows


def comparisons(names,summary,groups,data):
    out = ['# Suspended-grain measurements','',
           '[Test protocol](../README.md) · [Cold launches](cold.csv) · [Individual grains](drops.csv) · '
           '[Release heights](heights.csv) · [Stroke windows](windows.csv) · [Support graphs](support.csv)','',
           '![Release counts and drop distances](Suspension.svg)','',
           '## Release from rest','',
           'Every solver starts with 352 unsupported grains. Counts below require the same ID to remain '
           'within 50 µm of its starting position and clear of the initial bed for the whole sampled interval.','',
           '| Solver | 50 ms | 100 ms | 300 ms | 1 s | Exactly stationary at 1 s |',
           '| --- | ---: | ---: | ---: | ---: | ---: |']
    def row(*items):
        out.append('| '+' | '.join(map(str,items))+' |')
    for m in names:
        row(LABELS[m],*[summary[m,f]['suspended'] for f in FRAMES],summary[m,60]['exact'])
    out += ['', 'The vertical error is the root mean square difference from drag-free fall in mm. '
            'The 100 ms calculation excludes the 80 mm release. At 300 ms and 1 s contact with the bed '
            'is expected, so a ballistic error would be misleading.','',
            '| Solver | 50 ms error | 100 ms error | Stationary singles at 1 s | Raft members | Stack members |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for m in names:
        row(LABELS[m],*[f"{float(summary[m,f]['pre_impact_rmse_mm']):.3f}" for f in [3,6]],
            *[summary[m,60][k] for k in ['singles','raft_members','stack_members']])
    out += ['', '### Does the shape change the fall?', '',
            'Each number is the mean vertical drop in mm for the pre-impact subset. '
            'Rafts and stacks are averaged over their member IDs. The reference drops are '
            '12.258 mm at 50 ms and 49.033 mm at 100 ms.', '',
            '| Solver | Time | Single grains | Horizontal rafts | Vertical stacks |',
            '| --- | ---: | ---: | ---: | ---: |']
    for m in names:
        for f in (3,6):
            keep=[v for v in groups[m,f] if int(v['pre_impact'])]
            values=[mean(float(v['drop_mm']) for v in keep if v['shape']==shape)
                    for shape in ('single','raft','stack')]
            row(LABELS[m],f'{round(f*1000/60)} ms',*[f'{v:.3f}' for v in values])
    out += ['', 'The next table isolates vertical stacks. Each entry averages the 24 eligible grains '
            'at that level after 100 ms, using the three upper release heights. '
            'A small drop near the top can reveal delayed motion even when every grain has started to fall.', '',
            '| Solver | Bottom (mm) | Second | Middle | Fourth | Top (mm) |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for m in names:
        keep=[v for v in groups[m,6] if int(v['pre_impact']) and v['shape']=='stack']
        values=[mean(float(v['drop_mm']) for v in keep if int(v['index'])==i) for i in range(5)]
        row(LABELS[m],*[f'{v:.3f}' for v in values])
    out += ['', '### Did a grain start falling and then stop?', '',
            'The [final 100 ms](tail.csv) are checked separately. A late stall must remain above the '
            'initial bed with at least 5 mm clearance and stay within 50 µm of its 900 ms position '
            'through 1 s. The last column excludes grains that were already motionless from release.', '',
            '| Solver | Clear throughout final 100 ms | Still while clear | Still after earlier motion |',
            '| --- | ---: | ---: | ---: |']
    for m in names:
        late=[r for r in data['tail'] if r['model']==m]
        stalled={v['id'] for v in late if int(v['still_last100'])}
        moved={v['id'] for v in groups[m,60] if float(v['max_motion_um'])>50}
        row(LABELS[m],sum(int(v['clear_last100']) for v in late),len(stalled),len(stalled & moved))
    out += ['', '## Two seconds after the scoop clears the tray','',
            'Only grains disconnected from all supports at all five graph checks and still in all 121 frames '
            'qualify. The seed column counts those already disconnected at initialization with coordinates '
            'identical to their original values at the end. Initially connected counts grains originally '
            'connected to the tray. Previously detached grains can also move and freeze elsewhere.','',
            '| Slats | Solver | Detached and still | Unchanged seed | Initially connected | Gap >1 mm | Gap >5 mm |',
            '| ---: | --- | ---: | ---: | ---: | ---: | ---: |']
    for slots in [12,21]:
        for m in LABELS:
            for r in data['windows']:
                if r['model']==m and int(r['slats'])==slots and int(r['end'])==474:
                    row(slots,LABELS[m],*[f"{int(r[k]):,}" for k in ['frozen_detached','seed_detached_identical',
                        'initially_connected','clear1_frozen','clear5_frozen']])
    out += ['', '## Lift and raised hold','',
            'These intervals cover 150 ms during lift and 350 ms with the scoop raised. A stationary grain '
            'that remains connected to the scoop counts as supported.','',
            '| Slats | Solver | Lift, detached above 75 mm | Raised hold, all still above 75 mm | Raised hold, detached above 75 mm |',
            '| ---: | --- | ---: | ---: | ---: |']
    for slots in [12,21]:
        for m in LABELS:
            rows=[r for r in data['windows'] if int(r['slats'])==slots and r['model']==m]
            if rows:
                row(slots,LABELS[m],rows[0]['detached_above75'],rows[1]['still_above75'],rows[1]['detached_above75'])
    return '\n'.join(out)+'\n'


def svg(names,summary,groups):
    ink,muted='#172F40','#45606F'
    elements=['<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="724" viewBox="0 0 1140 724" '
              'font-family="Arial,Helvetica,sans-serif" role="img" aria-labelledby="title desc">',
              '<title id="title">What happens when grains start in midair?</title>',
              '<desc id="desc">Counts of stationary suspended grains at four times. Lower panel compares vertical travel '
              'to drag-free fall before possible impact with the bed.</desc>']
    def rect(x,y,w,h,c,r=0):
        elements.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="{h}" fill="{c}" rx="{r}"/>')
    def label(x,y,s,size=19,c=ink,bold=False,anchor='start'):
        elements.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" '
                        f'text-anchor="{anchor}" fill="{c}">{escape(str(s))}</text>')
    rect(0,0,1140,724,'#F7FAFA')
    rect(0,0,1140,8,'#00716A')
    label(32,53,'What happens when grains start in midair?',33,ink,True)
    label(32,88,'352 grains   /   32 individual grains, 32 horizontal rafts and 32 vertical stacks   /   Four release heights',20,muted)
    rect(32,110,1076,2,'#C6D8DB')
    label(32,151,'Still suspended',21,ink,True)
    for i,ms in enumerate((50,100,300,1000)):
        label(344+219*i,151,f'{ms:,} ms',20,muted,True,'middle')
    for j,model in enumerate(names):
        y=190+53*j
        rect(20,y-23,1100,49,'#E7EFF1' if j%2==0 else '#F7FAFA',5)
        label(32,y+8,LABELS[model],19,COLORS[model],True)
        for i,f in enumerate(FRAMES):
            x=251+219*i
            n=int(summary[model,f]['suspended'])
            rect(x,y-6,134,13,'#D2DEE2',4)
            rect(x,y-6,134*n/352,13,COLORS[model],4)
            label(x+187,y+8,n,20,ink,True,'end')
    label(32,353,'Suspended grains stayed within 50 µm of release and more than 5 mm above the initial bed.',19,muted)
    rect(32,376,1076,2,'#C6D8DB')
    label(32,414,'Mean drop before possible bed contact',23,ink,True)
    label(32,448,'Black ticks show the drag-free reference. Values are in millimetres.',19,muted)
    means={(m,f):mean(float(v['drop_mm']) for v in groups[m,f] if int(v['pre_impact'])) for m in names for f in (3,6)}
    lo=min(0,min(means.values()))
    hi=max(55,max(means.values()))
    def px(x,v):return x+310*(v-lo)/(hi-lo)
    for i,(f,n,ref) in enumerate([(3,352,12.2583125),(6,264,49.03325)]):
        x=251+444*i
        label(x,489,f'{round(f*1000/60)} ms    /    {n} grains    /    {ref:.2f} mm expected',18,muted,True)
        for j,m in enumerate(names):
            y=525+j*46
            if i==0:label(32,y+7,LABELS[m],19,COLORS[m],True)
            val=means[m,f]
            rect(x,y-6,310,12,'#D2DEE2',4)
            rect(min(px(x,0),px(x,val)),y-7,abs(px(x,val)-px(x,0)),14,COLORS[m],4)
            rect(px(x,ref)-1,y-11,2,22,ink)
            label(x+403,y+7,f'{val:.2f}',20,ink,True,'end')
    label(32,670,'The 100 ms comparison excludes the lowest release. By 300 ms all groups could have reached the bed.',18,muted)
    label(32,700,'Grains start at rest. The scoop is parked outside the tray for the entire test.',18,muted)
    output='\n'.join(elements+['</svg>',''])
    ElementTree.fromstring(output)
    return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,nargs='?')
    parser.add_argument('--out',type=Path,default=BASE/'Results')
    args=parser.parse_args()
    data=merge(args.source) if args.source else {k:read(BASE/'Results'/(k+'.csv')) for k in FIELDS}
    names,summary,groups,heights=verify_cold(data)
    verify_strokes(data)
    figure=svg(names,summary,groups)
    dest=args.out
    dest.mkdir(parents=True,exist_ok=True)
    if args.source:
        for key,rows in data.items():
            save(dest/(key+'.csv'),rows)
    save(dest/'heights.csv',heights)
    save(dest/'flight.csv',flight_stats(names,groups))
    (dest/'Suspension.svg').write_text(figure,encoding='utf8')
    (dest/'Comparison.md').write_text(comparisons(names,summary,groups,data),encoding='utf8')
    for m in names:
        print(m,'suspended',*[summary[m,f]['suspended'] for f in FRAMES])
    for r in data['windows']:
        if int(r['end'])==474:
            print(r['model'],r['slats'],'slats, detached',r['frozen_detached'],'initially connected',
                  r['initially_connected'],'clear by >5 mm',r['clear5_frozen'])


if __name__=='__main__':
    main()
