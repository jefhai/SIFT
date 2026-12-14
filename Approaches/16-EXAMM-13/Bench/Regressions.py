"""Read-only analysis of completed cold, withdrawal and pulse captures. NumPy and Python 3.10+."""
from pathlib import Path
from statistics import fmean
import csv, argparse, math, hashlib
import numpy as np

BED='9e957dafd4b8af673499b3054575f476cf9387c7a15002afefb01ad182d488ad'
FRAMES=[90,93,96,99,102,108,114,120,123,165,183,222,258,306,354,384,414,444,474]
def check(cond,message):
    if not cond:raise ValueError(message)
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def rows(path,model):
    with path.open(encoding='utf-8-sig',newline='') as f:
        data=[r for r in csv.DictReader(f) if r['model']==model]
    check(data,f'No {model} rows at {path}')
    return data
def save(path,data):
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(data)
def rmse(data):
    return math.sqrt(fmean(x*x for x in data))

def air(sources):
    releases,withdrawals=[],[]
    for task,count in [('Cold',352),('Long',804)]:
        initial=None
        for label,model,root in sources:
            loc=root/task
            drops=rows(loc/'drops.csv',model)
            totals=rows(loc/'cold.csv',model)
            tail=rows(loc/'tail.csv',model)
            check(len(drops)==count*4 and len(totals)==4 and len(tail)==count,'Incomplete release')
            for frame in [3,6,18,60]:
                block=[r for r in drops if int(r['frame'])==frame]
                ids={int(r['id']):tuple(r[k] for k in ('shape','height_mm','replica','index','x0_mm','y0_mm','z0_mm','r_mm')) for r in block}
                if initial is None:initial=ids
                check(len(ids)==len(block)==count and ids==initial,'Release seeds differ')
                check({int(r['id']) for r in tail}==set(ids),'Tail IDs differ')
                stat,=[r for r in totals if int(r['frame'])==frame]
                theory=.5*9806.65*(frame/60)**2
                for r in block:
                    check(abs(float(r['y0_mm'])-float(r['y_mm'])-float(r['drop_mm']))<2e-6,'Bad drop')
                    check(abs(float(r['reference_drop_mm'])-theory)<1e-6,'Bad free fall reference')
                    check(int(r['suspended'])==int(int(r['above_bed_all']) and float(r['max_motion_um'])<=50.),'Bad suspension label')
                check(sum(int(r['suspended']) for r in block)==int(stat['suspended']),'Suspension tally differs')
                expected=352 if task=='Cold' and frame==3 else 264 if task=='Cold' else 804
                groups={'all':block}
                if frame<=6:
                    check(sum(int(r['pre_impact']) for r in block)==expected,'Pre-impact selection differs')
                    if task=='Long':
                        for n in [2,5,8,12,18,22]:
                            group=[r for r in block if int(r['replica'])//10==n]
                            check(len(group)==12*n,'Incomplete long columns')
                            groups[f'depth{n}']=group
                            groups[f'top{n}']=[r for r in group if int(r['index'])==n-1]
                    else:
                        for kind in ['raft','single','stack']:
                            groups[kind]=[r for r in block if r['shape']==kind]
                        groups['top5']=[r for r in groups['stack'] if int(r['index'])==4]
                for group,pop in groups.items():
                    pre=[r for r in pop if int(r['pre_impact'])]
                    err=[float(r['drop_mm'])-theory for r in pre]
                    if pre and group=='all':
                        check(abs(rmse(err)-float(stat['pre_impact_rmse_mm']))<1e-6,'Release gate differs')
                    releases.append(dict(model=label,fixture=task,ms=round(frame*1000/60),group=group,
                        ids=len(pop),suspended=sum(int(r['suspended']) for r in pop),
                        pre_impact_ids=len(pre),target_mm=theory if pre else '',
                        mean_drop_mm=fmean(float(r['drop_mm']) for r in pre) if pre else '',
                        rmse_mm=rmse(err) if pre else '',worst_mm=max(map(abs,err)) if pre else '',
                        lateral_rms_mm=rmse(math.hypot(float(r['x_mm'])-float(r['x0_mm']),float(r['z_mm'])-float(r['z0_mm'])) for r in pre) if pre else '',
                        still_clear_last100=sum(int(r['still_last100']) for r in tail) if frame==60 else ''))
    for task,slats in [('Withdraw',12),('Shake',21)]:
        for label,model,root in sources:
            states=rows(root/task/'support.csv',model)
            windows=rows(root/task/'windows.csv',model)
            check([int(r['frame']) for r in states]==FRAMES,'Incomplete support frames')
            check(all(sum(int(r[k]) for k in ('tray_connected','tool_only','detached'))==1850398 for r in states),'Support partition')
            check(len(windows)==3,'Incomplete withdrawal')
            for r,(a,b,ns) in zip(windows,[(90,99,4),(102,123,5),(354,474,5)]):
                check(tuple(int(r[k]) for k in ('start','end','support_samples','motion_samples'))==(a,b,ns,b-a+1),'Window schedule differs')
                check(int(r['frozen_detached'])==int(r['seed_detached'])+int(r['initially_connected']),'Support count differs')
                check(0<=int(r['clear5_frozen'])<=int(r['frozen_detached'])<=int(r['still'])<=1850398,'Invalid withdrawal counts')
                withdrawals.append(dict(model=label,fixture=task,slats=slats,
                    **{k:r[k] for k in ('start','end','seconds','support_samples','motion_samples','frozen_detached',
                      'detached_exact','initially_connected','clear1_frozen','clear2_frozen','clear5_frozen','clear5_mass_g',
                      'offset_over_1mm','highest_detached_mm','detached_above75')},end_detached=next(q['detached'] for q in states if int(q['frame'])==b)))
    return releases,withdrawals

def pulses(base,new,who,tag):
    old=[('Grain','02-Grain'),('TRACE','05-TRACE'),('EXAMM10','13-EXAMM-10'),
         ('EXAMM11','14-EXAMM-11'),('EXAMM12','15-EXAMM-12')]
    inputs=[(a,a,b,base) for a,b in old]+[(tag,who,'16-EXAMM-13' if who=='EXAMM13' else '15-EXAMM-12',new)]
    names=['TRACE','EXAMM12',tag]
    manifest=[]
    data={}
    seed=None
    for label,model,folder,root in inputs:
        bed=root/folder/'Bed.bin'
        if bed.is_file():check(digest(bed)==BED,f'Unexpected pulse seed {bed}')
        for slats in [12,21]:
            path=root/f'{model}-{slats}.bin'
            d=np.fromfile(path,'<f8').reshape(16637,36)
            check(np.isfinite(d).all() and np.all(np.diff(d[:,0])>0),'Corrupt pulse rows')
            check(np.all(d[:,5:7]==np.floor(d[:,5:7])) and np.all((d[:,5]>=-1)&(d[:,5]<=8)),'Bad screen')
            check(np.all(d[:,9::9]==0),'Nonzero initial displacement')
            if seed is None:seed=d[:,:5]
            check(np.array_equal(seed,d[:,:5]),'Position, radius or ID differs')
            if ('TRACE',slats) in data:
                check(np.array_equal(data['TRACE',slats][:,6:8],d[:,6:8]),'Mass or initial hops differ')
            data[label,slats]=d
            manifest.append(dict(model=label,slats=slats,sha256=digest(path),bed_sha256=BED if bed.is_file() else 'not archived'))
    clearance=lambda keys:np.minimum.reduce([data[name,s][:,5] for name in keys for s in [12,21]])
    three=clearance(names)
    all_old=clearance([a for a,b in old])
    six=np.minimum(all_old,three)
    check(np.count_nonzero(all_old>=4)==6780,'Unexpected V12 cohort')
    out=[]
    for cohort,keep,horizon in [('three100',three>=4,4),('three200',three>=8,8),('six100',six>=4,4)]:
        if not keep.any():continue
        ids=hashlib.sha256(seed[keep,0].astype('<u4').tobytes()).hexdigest()
        for slats in [12,21]:
            for label in names:
                rows_=data[label,slats][keep]
                hold,pos,neg=rows_[:,9:].reshape(len(rows_),3,9).transpose(1,2,0)
                a,b=pos-hold,hold-neg
                odd=(a+b)*.5
                for k in range(horizon+1):
                    out.append(dict(cohort=cohort,slats=slats,model=label,ms=k*25,
                        ids=len(rows_),mass_g=rows_[:,7].sum(),sha256_ids=ids,
                        positive_minus_hold_mm=a[k].mean(),hold_minus_negative_mm=b[k].mean(),
                        odd_mean_mm=odd[k].mean(),odd_median_mm=np.median(odd[k]),
                        hold_rms_mm=np.sqrt(np.mean(hold[k]**2)),initial_rms_mm=np.sqrt(np.mean(rows_[:,8]**2)),
                        both_over_50um=int(np.sum((a[k]>.05)&(b[k]>.05))),
                        reverse_both_50um=int(np.sum((a[k]<-.05)&(b[k]<-.05)))))
    check(any(r['cohort']=='three100' for r in out),'No common pulse IDs through 100 ms')
    return out,manifest

def report(release,withdraw,pulse,tag,dry):
    names=['EXAMM12',tag]
    def find(source,**keys):
        item,=[r for r in source if all(r[k]==v for k,v in keys.items())]
        return item
    s=['# Release, withdrawal and pulse checks','']
    if dry:s+=['**Dry run only. The repeat column uses copies of archived EXAMM‑12 inputs.**','']
    s+=['[Release](Release.csv) · [Withdrawal](Withdrawal.csv) · [Pulse traces](Pulse.csv) · [Pulse digests](RegressionInputs.csv)','',
        '## Release from rest','',
        'Both models use identical starting grain IDs and geometry. Vertical error uses the drag-free reference before impact. A suspended grain remained above the bed within 50 µm of its starting position. No matched compact TRACE release or withdrawal capture was available.','',
        '| Fixture | Model | Suspended at 50 ms | Eligible at 100 ms | 100 ms RMSE in mm | Mean top drop in mm¹ | Still clear in last 100 ms |',
        '|---|---|---:|---:|---:|---:|---:|']
    for task,top in [('Cold','top5'),('Long','top22')]:
        for name in names:
            def get(ms,group='all'):return find(release,fixture=task,model=name,group=group,ms=ms)
            a,b,c=get(50),get(100),get(1000)
            s.append(f"| {task} | {name} | {a['suspended']} / {a['ids']} | {b['pre_impact_ids']} | {b['rmse_mm']:.4f} | {get(100,top)['mean_drop_mm']:.3f} | {c['still_clear_last100']} |")
    s+=['','¹ The top grain of each eligible five-grain stack or 22-grain column after 100 ms should fall 49.033 mm. The final column covers 900–1,000 ms.','',
        '## Stationary detached IDs','',
        'Each cell counts grains moving at most 50 µm from the start of the window and disconnected from tray and tool at every sampled support check. The final column counts those with over 5 mm clearance in the last window. Counts can include grains isolated in the seed.','',
        '| Stroke | Model | 150 ms lift | 350 ms hold | 2 s after withdrawal | Clear by 5 mm |',
        '|---|---|---:|---:|---:|---:|']
    for task in ('Withdraw','Shake'):
        for name in names:
            a,b,c=[int(r['frozen_detached']) for r in withdraw if r['model']==name and r['fixture']==task]
            clear=find(withdraw,model=name,fixture=task,start='354')['clear5_frozen']
            s.append(f'| {task} | {name} | {a} | {b} | {c} | {clear} |')
    n=next(r['ids'] for r in pulse if r['cohort']=='three100')
    s+=['','## Mirrored 9 mm lateral pulse','',
        f"The primary group contains {n:,} fixed IDs with 5 mm clearance in all three models, both slat settings and all three branches through 100 ms. Positive and negative responses are measured relative to the stationary command. Both must exceed 50 µm in the requested direction to count. The signed response is half the mean positive-minus-negative displacement.",'',
        '| Slats | Model | Both at 25 ms | Both at 50 ms | Both at 100 ms | Signed mean at 100 ms in mm |',
        '|---:|---|---:|---:|---:|---:|']
    for slats in [12,21]:
        for name in ['TRACE',*names]:
            a,b,c=[find(pulse,model=name,slats=slats,cohort='three100',ms=k) for k in (25,50,100)]
            s.append(f"| {slats} | {name} | {a['both_over_50um']} | {b['both_over_50um']} | {c['both_over_50um']} | {c['odd_mean_mm']:.5f} |")
    s+=['','A higher count indicates greater sensitivity. No independent physical target specifies the correct magnitude. The CSV separately tracks IDs screened through 200 ms when available.']
    six=[r for r in pulse if r['cohort']=='six100']
    if six:
        both=lambda name:' and '.join(str(find(six,model=name,slats=slats,ms=100)['both_over_50um']) for slats in [12,21])
        s+=['',f"The older five-model screen retained 6,780 IDs. Intersecting it with this run leaves {six[0]['ids']:,} IDs. On that stricter screen, the 100 ms bidirectional counts with 12 and 21 slats respectively were {both('TRACE')} for TRACE, {both('EXAMM12')} for EXAMM12 and {both(tag)} for {tag}."]
    s+=['','All EXAMM‑12 and TRACE results use archived captures. TRACE denotes the compact SIFT implementation.']
    return '\n'.join(s)+'\n'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scratch',type=Path)
    parser.add_argument('report',type=Path)
    parser.add_argument('archive',type=Path,nargs='?',help='Checks/Examm12 or its Bench/Final directory')
    parser.add_argument('--repeat-12',action='store_true',help='Dry run on copied EXAMM-12 files only')
    args=parser.parse_args()
    scratch=args.scratch.resolve()
    base=args.archive.resolve() if args.archive else next((p/'Examm12' for p in scratch.parents if (p/'Examm12/Air/Run').is_dir()),None)
    check(base is not None,'Supply the archived EXAMM-12 scratch root')
    if base.name.lower()=='final':base=base.parents[1]
    who,tag=('EXAMM12','Repeat12') if args.repeat_12 else ('EXAMM13','EXAMM13')
    air_data=[('EXAMM12','EXAMM12',base/'Air/Run'),(tag,who,scratch/'Air')]
    release,withdrawal=air(air_data)
    pulse,manifest=pulses(base/'Bench/Final/Pulses',scratch/'Pulse',who,tag)
    intro=report(release,withdrawal,pulse,tag,args.repeat_12)
    if args.repeat_12:
        for results in (release,withdrawal,pulse):
            strip=lambda name:[{k:v for k,v in r.items() if k!='model'} for r in results if r['model']==name]
            check(strip('Repeat12')==strip('EXAMM12'),'Copied control differs')
    args.report.mkdir(parents=True,exist_ok=True)
    for name,data in [('Release',release),('Withdrawal',withdrawal),('Pulse',pulse),('RegressionInputs',manifest)]:
        save(args.report/(name+'.csv'),data)
    (args.report/'Regressions.md').write_text(intro,encoding='utf8')
    print('Regression report written to',args.report)
if __name__=='__main__':main()
