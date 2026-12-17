"""Repeatable EXAMM-18 and EXAMM-19 comparison. No training or model selection."""
import argparse,csv,json,os,subprocess,sys
from pathlib import Path
from statistics import mean,median
here=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def rows(p):
    with p.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def one(table,case,surface,t):
    row,=[r for r in table if r['case']==case and r['surface']==surface and float(r['t'])==t]
    assert int(row['n'])==(5043 if case=='pour' else 7557)
    return row
def summarize(out,options):
    bench=read(out/'performance.json')
    app=read(out/'frames.json')
    assert bench['edge']==app['browser']
    report=['# EXAMM‑18 and EXAMM‑19 benchmark','',f"Edge {app['browser']}, {app['width']} × {app['height']}, {', '.join(bench['hardware'])}. Lower GPU times are better. FPS is measured in the rendered auger. Time advanced is simulated milliseconds per wall-clock second.",'',
      '| Grains | Model | GPU median (ms) | GPU p95 (ms) | Rendered FPS | Time advanced (ms/s) |','|---:|---|---:|---:|---:|---:|']
    for n in [120000,300000]:
        for v in [18,19]:
            match=lambda r:r['model']==v and r['count']==n
            records=[r for r in bench['rows'] if match(r)]
            assert len(records)==bench['frames']*bench['trials']
            summary,=[s for s in bench['summary'] if match(s)]
            samples=[s for s in app['rows'] if match(s)]
            assert len(samples)==2 and all(len(s['values'])==41 for s in samples)
            report.append(f"| {n:,} | EXAMM-{v} | {summary['median_ms']:.2f} | {summary['p95_ms']:.2f} | {mean(s['fps'] for s in samples):.2f} | {mean(s['sim_ms_per_second'] for s in samples):.1f} |")
    report+=['',f"Each solver ran {bench['trials']} timed trials with {bench['frames']} frames after 16 warm-up frames per trial. A solver frame advances exactly 20 physics ticks. The rendered measurement averages two independent 40-frame samples with normal frame pacing. It includes variable simulation work and the app’s automatic shadow policy.",'',
             '## Reference checks','',
             '| Model | Full checks passed | Bare discharge height error, median (range) | Bare R90 error, median | Mat height error, median | Mat R90 error, median |',
             '|---|---:|---:|---:|---:|---:|']
    reference=[r for r in rows(here.parents[1]/'20-EXAMM-17/Reference/dem.csv') if int(r['hz'])==24000 and float(r['kScale'])==1]
    passed={}
    for v in [18,19]:
        path=out/str(v)
        checks=(path/'checks.txt').read_text().splitlines()
        assert len(checks)==22 and all(x.startswith(('PASS','FAIL')) for x in checks)
        passed[v]=sum(x.startswith('PASS') for x in checks)
        runs=[path]+[out/(str(v)+c) for c in 'abc']
        errors={}
        for surface in ['bare','mat']:
            ref=one(reference,'pour',surface,3)
            for run in runs:
                info=read(run/f'{v}-{surface}.json')
                assert info['edge']==bench['edge']
                for name in [f'auger{v}.js','auger-seed.js']+([f'solver/auger{v}.wgsl'] if surface=='bare' else []):
                    assert info['hashes'][name]==bench['hashes'][name],(run,name)
                x=one(rows(run/'gpu.csv'),'pour',surface,3)
                assert x['model']=='EXAMM-'+str(v)
                for k in ('r90','top99'):errors.setdefault((surface,k),[]).append(100*abs(float(x[k])/float(ref[k])-1))
        h=errors['bare','top99']
        report.append(f"| EXAMM-{v} | {passed[v]}/22 | {median(h):.2f}% ({min(h):.2f}–{max(h):.2f}%) | {median(errors['bare','r90']):.2f}% | {median(errors['mat','top99']):.2f}% | {median(errors['mat','r90']):.2f}% |")
    report+=['','The median uses four replays including the full suite. Both solvers receive the same recorded 5,043 incoming grains. Heights use the 99th percentile of grain tops. R90 is the radius containing 90% of grain centres. Values compare against the 24 kHz soft-sphere DEM at three seconds. These development checks use synthetic material assumptions.','',
             '## Contact RMSE on 5,000 fresh histories','','| Output | EXAMM-18 | EXAMM-19 | Reduction |','|---|---:|---:|---:|']
    audit=read(here.parent/'Train/audit.json')['fresh']
    assert audit['n']==5000
    for label,a,b in zip(['Sliding','Rolling','Rebound','Recovery'],audit['18'],audit['19']):
        report.append(f'| {label} | {a:.6f} | {b:.6f} | {100*(1-b/a):.1f}% |')
    report+=['','[EXAMM-18 checks](18/checks.txt) · [EXAMM-19 checks](19/checks.txt) · [GPU samples](performance.json) · [Adaptive frames](frames.json) · [20-tick rendered frames](fixed-frames.json)','']
    if (out/'windows.csv').is_file():
        runs=rows(out/'windows.csv')
        assert len(runs)==8 and all([int(r[k]) for k in ['rpm','steps','frames']]==[150,20,40] for r in runs)
        sizes={(r['width'],r['height']) for r in runs}
        assert len(sizes)==1
        width,height=sizes.pop()
        win=['## Windows player', '',f'D3D11, {width} × {height}. Every frame advances 20 ticks with a 150 RPM auger. Each entry combines two 40-frame blocks after 16 warm-up frames per block. One pixel is read back at the start and end of each block to wait for the GPU. The frame rate uses total frames divided by elapsed wall time and includes offscreen scene rendering.', '',
             '| Grains | EXAMM-18 FPS | EXAMM-19 FPS | FPS gain | Frame time reduction |','|---:|---:|---:|---:|---:|']
        for n in (120000,300000):
            fps=[]
            for v in [18,19]:
                selected=[r for r in runs if int(r['model'])==v and int(r['count'])==n]
                assert sorted(int(r['trial']) for r in selected)==[0,1]
                fps.append(80/sum(float(r['seconds']) for r in selected))
            a,b=fps
            win.append(f'| {n:,} | {a:.2f} | {b:.2f} | {100*(b/a-1):.1f}% | {100*(1-a/b):.1f}% |')
        report[2:2]=win+['','[Windows measurements](windows.csv)','','## WebGPU','','']
    report+=['','## Change against EXAMM-18','','The speed goal is 20% more frames per second. The contact goal is a 20% drop in the mean of the four per-response RMSE ratios. A negative reduction means worse accuracy. The full physics checks use the original thresholds.','',
             '| Measurement | EXAMM-18 | EXAMM-19 | Change toward goal | 20% goal |','|---|---:|---:|---:|---|']
    def target(label,a,b,higher=False):
        gain=(b/a-1 if higher else 1-b/a)*100
        status='PASS' if gain>=20 else 'MISS'
        report.append(f'| {label} | {a:.5g} | {b:.5g} | {gain:+.2f}% | {status} |')
    a,b=audit['18'],audit['19']
    target('Mean relative contact RMSE',1,mean(y/x for x,y in zip(a,b)))
    target('Pooled contact RMSE',mean(x*x for x in a)**.5,mean(x*x for x in b)**.5)
    for k in ['original','impacts','unseen']:
        data=read(here.parent/'Train/audit.json')[k]
        target(k.title()+' relative contact RMSE',1,mean(y/x for x,y in zip(data['18'],data['19'])))
    fixed_app=read(out/'fixed-frames.json')
    assert fixed_app['browser']==app['browser'] and len(fixed_app['rows'])==8
    for n in [120000,300000]:
        def rendered_fixed(v):
            block=[r for r in fixed_app['rows'] if r['count']==n and r['model']==v]
            assert len(block)==2 and all(r['ticks']==800 and len(r['values'])==41 and all(s['ticks']==20 for s in r['values']) for r in block)
            return 80/sum(r['seconds'] for r in block)
        target(f'Web rendered FPS at {n:,}, 20 ticks',rendered_fixed(18),rendered_fixed(19),True)
        def rate(v):return mean(r['fps'] for r in app['rows'] if r['model']==v and r['count']==n)
        def fixed(v):return next(r['solver_fps'] for r in bench['summary'] if r['model']==v and r['count']==n)
        target(f'Web adaptive FPS at {n:,}',rate(18),rate(19),True)
        target(f'Web fixed-work solver FPS at {n:,}',fixed(18),fixed(19),True)
        if (out/'windows.csv').exists():
            def windows(v):return 80/sum(float(r['seconds']) for r in runs if int(r['model'])==v and int(r['count'])==n)
            target(f'Windows rendered FPS at {n:,}',windows(18),windows(19),True)
    for surface in ['bare','mat']:
        for name in ['top99','r90']:
            ref=float(one(reference,'pour',surface,3)[name])
            def pile(v):
                return median(100*abs(float(one(rows(out/(str(v)+c)/'gpu.csv'),'pour',surface,3)[name])/ref-1) for c in ['','a','b','c'])
            target(surface.title()+' pour '+name+' error (%)',pile(18),pile(19))
    report+=['','Relative contact RMSE gives each output equal weight after dividing by its own EXAMM-18 error. Pooled RMSE weights every scalar prediction equally and is dominated by the sliding classification. These are errors against the synthetic contact teacher. Pile results use the separate DEM reference. The three short repeats measure geometry at three seconds. The ten-second suite supplies the drift checks.','',
             'The browser may hit its frame cap or change how much simulated time it advances. The extra 20-tick browser test sets only the time increment and verifies actual angular travel on every frame. Its FPS uses total frames divided by elapsed time. Fixed-work solver FPS is the reciprocal of median GPU time and excludes rendering. Windows measures the full offscreen frame with a fixed workload.','']
    # Apply the original geometry thresholds to every available replay.
    # Short runs do not cover the ten-second drift test.
    repeats=['## Repeatability against DEM','',
             'The full 22 checks above cover one run per model. This separate audit applies the same geometry limits to all four runs. A single exceedance fails repeatability. Heights and radii are in millimetres.','',
             '| Model | Run | Bare H99 | H99 error | Bare R90 | Mat H99 | Mat R90 | Geometry |',
             '|---|---|---:|---:|---:|---:|---:|---|']
    failures=[]
    regression={}
    for v in (18,19):
        regression[v]=0
        for suffix in ['','a','b','c']:
            path=out/(str(v)+suffix)
            table=rows(path/'gpu.csv')
            count=0
            for surface in ['bare','mat']:
                for case,t in [('cone',4),('pour',3)]:
                    r=one(table,case,surface,t)
                    ref=one(reference,case,surface,t)
                    cases=[(key,100*abs(float(r[key])/float(ref[key])-1),5 if case=='cone' else 20,'%') for key in ('top99','r90')]
                    if case=='cone':
                        cases.append(('slope',abs(float(r['angle'])-float(ref['angle'])),3,' degrees'))
                    for key,value,limit,unit in cases:
                        if 0<=value<=limit:count+=1
                        else:failures.append(f'- EXAMM-{v}, run {suffix or "full"}, {surface} {case} {key} error measured {value:.2f}{unit} against a {limit}{unit} limit.')
            regression[v]+=10-count
            bare=one(table,'pour','bare',3)
            mat=one(table,'pour','mat',3)
            h=float(bare['top99'])
            err=100*abs(h/float(one(reference,'pour','bare',3)['top99'])-1)
            repeats.append(f"| EXAMM-{v} | [{suffix or 'full'}]({path.name}/gpu.csv) | {h:.3f} | {err:.2f}% | {float(bare['r90']):.2f} | {float(mat['top99']):.3f} | {float(mat['r90']):.2f} | {count}/10 |")
    ref=one(reference,'pour','bare',3)
    repeats+=['',f"Bare-floor DEM at three seconds had H99 of {float(ref['top99']):.3f} mm and R90 of {float(ref['r90']):.2f} mm. Each run uses the same 5,043 incoming grains. Contact order can vary between GPU dispatches. This audit does not isolate a cause for the variation.",'']
    for v in (18,19):
        repeats.append(f"- EXAMM-{v} {'FAIL' if regression[v] else 'PASS'} · {40-regression[v]}/40 geometry checks")
    report+=repeats+failures+['']
    if (out/'Development/README.md').exists():
        report+=['[Implementation trials](Development/README.md) · [Windows seed verification](windows-proof.txt) · [Artifact checksums](artifacts.json)','']
    if (out/'windows.csv').exists():
        from plot import chart
        chart(out,audit,passed,regression)
        report[2:2]=['![Equal-work FPS and contact error](Comparison.svg)','']
    (out/'Report.md').write_text('\n'.join(report),encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    print('\n'.join(report))
    return int(passed[19]!=22 or (getattr(options,'strict_repeats',False) and regression[19]>0))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results',type=Path)
    parser.add_argument('--web',type=Path,default=Path(os.environ.get('SIFT_WEB',here.parents[3]/'SiftWeb/public')))
    parser.add_argument('--report-only',action='store_true')
    parser.add_argument('--strict-repeats',action='store_true',help='Also fail the process for any short-run EXAMM-19 geometry miss.')
    args=parser.parse_args()
    out=args.results.resolve()
    if args.report_only:return summarize(out,args)
    out.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,SIFT_WEB=str(args.web.resolve()))
    for script in ['performance','rendered']:
        subprocess.run(['node',here/(script+'.cjs'),out],env=env,check=True)
    subprocess.run(['node',here/'rendered.cjs',out,'--fixed'],env=env,check=True)
    for key in ['18','19','18a','19a','19b','18b','18c','19c']:
        dest=out/key
        quick=len(key)>2
        p=subprocess.run([sys.executable,'-B',here/'accuracy.py',dest,'--model',key[:2],*(['--quick'] if quick else [])],env=env)
        if p.returncode and (quick or p.returncode!=1 or not (dest/'checks.txt').exists()):p.check_returncode()
    return summarize(out,args)
if __name__=='__main__':sys.exit(main())
