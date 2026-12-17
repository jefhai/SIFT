"""Repeatable EXAMM-17 and EXAMM-18 comparison. No training or model selection."""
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
def summarize(out):
    bench=read(out/'performance.json')
    app=read(out/'frames.json')
    assert bench['edge']==app['browser']
    report=['# EXAMM‑17 and EXAMM‑18 benchmark','',f"Edge {app['browser']}, {app['width']} × {app['height']}, {', '.join(bench['hardware'])}. Lower GPU times are better. FPS is measured in the rendered auger. Time advanced is simulated milliseconds per wall-clock second.",'',
      '| Grains | Model | GPU median (ms) | GPU p95 (ms) | Rendered FPS | Time advanced (ms/s) |','|---:|---|---:|---:|---:|---:|']
    for n in [120000,300000]:
        for v in [17,18]:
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
    for v in [17,18]:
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
             '## Contact RMSE on 5,000 fresh histories','','| Output | EXAMM-17 | EXAMM-18 | Reduction |','|---|---:|---:|---:|']
    audit=read(here.parent/'Train/audit.json')['fresh']
    assert audit['n']==5000
    for label,a,b in zip(['Sliding','Rolling','Rebound','Recovery'],audit['17'],audit['18']):
        report.append(f'| {label} | {a:.6f} | {b:.6f} | {100*(1-b/a):.1f}% |')
    report+=['','[EXAMM-17 checks](17/checks.txt) · [EXAMM-18 checks](18/checks.txt) · [GPU samples](performance.json) · [Frame completion times](frames.json)','']
    if (out/'windows.csv').is_file():
        runs=rows(out/'windows.csv')
        assert len(runs)==8 and all([int(r[k]) for k in ['rpm','steps','frames']]==[150,20,40] for r in runs)
        sizes={(r['width'],r['height']) for r in runs}
        assert len(sizes)==1
        width,height=sizes.pop()
        win=['## Windows player', '',f'D3D11, {width} × {height}. Every frame advances 20 ticks with a 150 RPM auger. Each entry combines two 40-frame blocks after 16 warm-up frames per block. One pixel is read back at the start and end of each block to wait for the GPU. The frame rate uses total frames divided by elapsed wall time and includes offscreen scene rendering.', '',
             '| Grains | EXAMM-17 FPS | EXAMM-18 FPS | FPS gain | Frame time reduction |','|---:|---:|---:|---:|---:|']
        for n in (120000,300000):
            fps=[]
            for v in [17,18]:
                selected=[r for r in runs if int(r['model'])==v and int(r['count'])==n]
                assert sorted(int(r['trial']) for r in selected)==[0,1]
                fps.append(80/sum(float(r['seconds']) for r in selected))
            a,b=fps
            win.append(f'| {n:,} | {a:.2f} | {b:.2f} | {100*(b/a-1):.1f}% | {100*(1-a/b):.1f}% |')
        report[2:2]=win+['','[Windows measurements](windows.csv)','','## WebGPU','','']
    (out/'Report.md').write_text('\n'.join(report),encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    print('\n'.join(report))
    return int(passed[18]!=22)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results',type=Path)
    parser.add_argument('--web',type=Path,default=Path(os.environ.get('SIFT_WEB',here.parents[3]/'SiftWeb/public')))
    parser.add_argument('--report-only',action='store_true')
    args=parser.parse_args()
    out=args.results.resolve()
    if args.report_only:return summarize(out)
    out.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,SIFT_WEB=str(args.web.resolve()))
    for script in ['performance','rendered']:
        subprocess.run(['node',here/(script+'.cjs'),out],env=env,check=True)
    for key in ['17','18','17a','18a','18b','17b','17c','18c']:
        dest=out/key
        quick=len(key)>2
        p=subprocess.run([sys.executable,'-B',here/'accuracy.py',dest,'--model',key[:2],*(['--quick'] if quick else [])],env=env)
        if p.returncode and (quick or p.returncode!=1 or not (dest/'checks.txt').exists()):p.check_returncode()
    return summarize(out)
if __name__=='__main__':sys.exit(main())

