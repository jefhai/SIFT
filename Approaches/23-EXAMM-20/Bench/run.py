"""Validate saved measurements and rebuild the EXAMM-20 report."""
import argparse
import sys
import csv
import json
from pathlib import Path

here = Path(__file__).resolve().parents[1]
profiles = ('19', '20', '20fast')
names = dict(zip(profiles, ('EXAMM-19','20 fixed-rate control','EXAMM-20')))
counts = (120000, 300000)

def require(cond, what):
    if not cond:
        raise ValueError(what)

def table_csv(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def load(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def rate(rows):
    return sum(r['frames'] for r in rows)/sum(r['seconds'] for r in rows)

def frames(root, windows, long):
    if windows:
        rows = table_csv(root/('long-windows.csv' if long else 'windows.csv'))
        for r in rows:
            require((int(r['width']),int(r['height']),int(r['rpm']))==(1366,768,150), 'Windows workload')
            r['hz'] = 60*int(r['steps'])
    else:
        trace = load(root/('endurance.json' if long else 'fixed-frames.json'))
        require((trace['width'],trace['height'])==(1366,768), 'Web viewport')
        rows = trace['rows']
        for r in rows:
            v = r['values']
            r['frames'] = len(v)-1
            require(r['ticks']*60==r['frames']*r['hz'] and all(s['rpm']==150 and s['ticks']*60==s['hz']==r['hz'] for s in v), 'Web substeps')
            require(abs(v[-1]['ms']-v[0]['ms']-1000*r['seconds'])<.001, 'Web elapsed time')
    for r in rows:
        r.update(model=str(r['model']),count=int(r['count']),frames=int(r['frames']),seconds=float(r['seconds']))
        require(r['seconds']>0 and abs(float(r['fps'])-rate([r]))<.001, 'Invalid FPS')
        require(r['frames']==((60 if windows else 600) if long else 40), 'Unexpected sample length')
        nominal=r['frames']*(7 if r['model']=='20fast' else 20)
        extra=105 if long and int(r['trial'])==0 else 0
        updates=int(r['physical_updates']) if windows else sum(s['updates'] for s in r['values'][1:])
        require(updates==nominal+extra,'Physical update count does not match simulation time')
        require(r['hz']==(FAST_HZ if r['model']=='20fast' else 1200), 'Unexpected timestep')
    expected = [('20fast',300000,i) for i in range(10 if windows else 1)] if long else [(v,n,i) for v in profiles for n in counts for i in range(2)]
    require(sorted((r['model'],r['count'],int(r['trial'])) for r in rows)==sorted(expected), 'Incomplete trials')
    return rows

def report(root):
    win, edge = (frames(root,w,False) for w in (True,False))
    lw, le = (frames(root,w,True) for w in (True,False))
    perf = load(root/'performance.json')
    require(len(perf['seeds'])==2 and len(perf['rows'])==6*perf['trials']*perf['frames'], 'Timestamp coverage')
    wk = [rate([r]) for r in lw]
    v = le[0]['values']
    ek = [60000/(v[i+60]['ms']-v[i]['ms']) for i in range(0,600,60)]
    lines = ['# EXAMM-20 · 300,000 grains', '',
             '## EXAMM-20 from release to ten seconds', '',
             'This run includes the first 250 ms of finer steps. EXAMM-20 runs 4,305 actual physics updates over 600 frames. The first 15 frames use 14 updates each and subsequent frames use 7. Each 60-frame block advances one simulated second. FPS is total frames divided by elapsed wall time. The range describes blocks, not individual frames.', '',
             '| Platform | 600 frames, FPS | Block range, FPS | Blocks ≥60 | Mean ≥60 |',
             '|---|---:|---:|---:|---|']
    for label,data,blocks in [('Windows D3D11',lw,wk),('Edge WebGPU',le,ek)]:
        lines.append(f'| {label} | {rate(data):.2f} | {min(blocks):.2f}–{max(blocks):.2f} | {sum(x>=60 for x in blocks)}/10 | {"PASS" if rate(data)>=60 else "FAIL"} |')
    lines += ['', '## Matched short trials', '',
              'RTX 5070 Ti, 1366 × 768, 150 rpm, mat enabled. Same initial centres and radii within each platform. Two 40-frame trials in reversed order after 16 warm-up frames, with 1/60 s of physics per frame. The last two columns measure WebGPU simulation alone via GPU timestamps.', '',
              '| Grains | Profile | Steady Hz | Windows FPS | Edge FPS | Median ms | p95 ms |','|---:|---|---:|---:|---:|---:|---:|']
    for n in counts:
        for m in profiles:
            def select(rows):
                return [r for r in rows if int(r['count'])==n and str(r['model'])==m]
            w, e = select(win), select(edge)
            gpu, = select(perf['summary'])
            lines.append(f"| {n:,} | {names[m]} | {w[0]['hz']} | {rate(w):.2f} | {rate(e):.2f} | {gpu['median_ms']:.2f} | {gpu['p95_ms']:.2f} |")
    lines += ['', '## Physics validation', '',
              'One point per inherited WebGPU check. The bare and mat fixtures use synthetic reference data. See each linked checklist for thresholds and actual values. Contact losses are snapshots, not cumulative counts.', '',
              '| Profile | Passed | Peak dropped contacts, 300k idle | Final idle kinetic energy, J/kg |','|---|---:|---:|---:|']
    failures=[]
    for m in profiles:
        folder = root/m
        base = m[:2]
        sha = perf['hashes'][f'solver/auger{m}.wgsl']
        info = load(folder/'impact-info.json')
        bed = table_csv(folder/'bed.csv')
        idle = [r for r in bed if r['job']=='idle_300k']
        require(info['wgsl_sha256']==sha and all(r['wgsl_sha256']==sha for r in bed),'Shader mismatch')
        require(info['driver_sha256']==perf['hashes'][f'auger{base}.js'], 'Driver mismatch')
        require(load(folder/f'{base}-bare.json')['hashes'][f'solver/auger{m}.wgsl']==sha,'Fixture mismatch')
        require(int(idle[-1]['tick'])==2*(FAST_HZ if m=='20fast' else 1200), 'Incomplete physics duration')
        checks = (folder/'checks.txt').read_text().strip().splitlines()
        require(len(checks)==22 and all(c.startswith(('PASS |','FAIL |')) for c in checks),'Incomplete validation')
        misses = [c for c in checks if c.startswith('FAIL')]
        peak = max(int(r['dropped_directed_contacts']) for r in idle)
        lines.append(f"| [{names[m]}]({m}/checks.txt) | {22-len(misses)}/22 | {peak} | {float(idle[-1]['kinetic_J_per_kg']):.6g} |")
        if misses:
            failures.extend(['', '### '+names[m]+' failures', '', '```', *misses, '```'])
    lines += failures
    lines += ['', '## Correction against the first 420 Hz attempt', '',
              'These are the first complete runs of the two solver versions. Comparisons are against the same computational reference. Changes include the trained weights, release timestep, storage capacity and projection schedule.', '',
              '| Metric | Original | Corrected | Limit |','|---|---:|---:|---:|']
    def extract(filename):
        pairs={}
        for line in filename.read_text().strip().splitlines():
            status,k,values=map(str.strip,line.split('|'))
            pairs[k]=tuple(map(float,values.split('<=')))
        return pairs
    original=extract(root/'Development/uniform-checks.txt')
    changed=extract(root/'20fast/checks.txt')
    for k,(before,bound) in original.items():
        after,threshold=changed[k]
        require(bound==threshold,k)
        if 'cone' in k or 'pour' in k or 'restitution' in k:
            lines.append(f'| {k} | {before:.5f} | {after:.5f} | {bound:g} |')
    dem=table_csv(here.parent/'20-EXAMM-17/Reference/dem.csv')
    def geometry(data):
        out={}
        for r in data:
            case,surface=r['case'],r['surface']
            if float(r['kScale'])!=1 or float(r['t'])!=(4 if case=='cone' else 3):
                continue
            ref,=[a for a in dem if a['case']==case and a['surface']==surface and int(a['hz'])==24000 and float(a['kScale'])==1 and float(a['t'])==float(r['t'])]
            require(int(r['n'])==int(ref['n']), 'Count mismatch')
            for key in (['angle','r90','top99'] if case=='cone' else ['r90','top99']):
                x=float(r[key])
                y=float(ref[key])
                out[surface+' '+case+' '+key]=(abs(x-y) if key=='angle' else abs(x/y-1)*100,3 if key=='angle' else 5 if case=='cone' else 20)
        require(len(out)==10,'Missing geometry tests')
        return out
    lines+=['','## Repeatability of EXAMM-20','',
            'Four additional runs repeat the 10 geometry comparisons. The cone is evaluated at 4 s and the pour at 3 s. An angle is measured in degrees, other errors in percent. The initial suite above remains separate.', '',
            '| Trial | Passed | Bare pour height error | Mat pour radius error | Failed thresholds |','|---|---:|---:|---:|---|']
    total=0
    for i in range(1,5):
        folder=root/'Repeats'/str(i)
        require(load(folder/'20-bare.json')['hashes']['solver/auger20fast.wgsl']==perf['hashes']['solver/auger20fast.wgsl'],'Invalid repeat')
        g=geometry(table_csv(folder/'gpu.csv'))
        lost=[name for name,(v,b) in g.items() if v>b]
        total+=len(lost)
        lines.append(f"| {i} | {10-len(lost)}/10 | {g['bare pour top99'][0]:.2f}% | {g['mat pour r90'][0]:.2f}% | {', '.join(lost) or 'None'} |")
    lines+=['',f"Repeatability {'FAIL' if total else 'PASS'} with {40-total}/40 comparisons within limits."]
    lines += ['', '## Moving auger at 300,000 grains', '',
              'An additional run reads back the last physics update of every frame for ten seconds. Counts are directed contacts that did not fit in a grain’s history slots. A zero only covers the sampled updates. Mat occupancy is the number of grains near the mat surface at the end.', '',
              '| Profile | Frames with losses | Peak lost | Peak grains affected | Final mat occupancy |','|---|---:|---:|---:|---:|']
    for m in profiles:
        drive=table_csv(root/m/'drive300k.csv')
        require(len(drive)==601 and all(r['wgsl_sha256']==perf['hashes'][f'solver/auger{m}.wgsl'] and int(r['grains'])==300000 and int(r['rpm'])==150 and int(r['tick'])==(7 if m=='20fast' else 20)*i for i,r in enumerate(drive)),'Moving-bed audit')
        if m=='20fast':
            require(all(int(r['physical_updates'])==7*i+min(7*i,105) for i,r in enumerate(drive)), 'Missing release substeps')
        lost=[int(r['dropped_directed_contacts']) for r in drive[1:]]
        peak=max(int(r['grains_with_drops']) for r in drive)
        lines.append(f"| [{names[m]}]({m}/drive300k.csv) | {sum(x>0 for x in lost)}/600 | {max(lost):,} | {peak:,} | {int(drive[-1]['near_mat_surface']):,} |")
    audit=load(here/'Train/audit.json')
    fresh=audit['fresh']
    lines += ['', '## Contact prediction', '',
              f"RMSE on {fresh['n']:,} fresh synthetic contact histories. A positive change means higher error. The control and release solver use the same refitted cell.", '',
              '| Output | EXAMM-19 | EXAMM-20 | Error change |','|---|---:|---:|---:|']
    for i,k in enumerate(('Sliding','Rolling','Rebound','Recovery')):
        lines.append(f"| {k} | {fresh['19'][i]:.7f} | {fresh['20'][i]:.7f} | {-100*fresh['relative_reduction'][i]:+.2f}% |")
    slow=load(here/'Train/Refit/fresh420.json')
    lines+=['','### Refit on mixed step sizes','',
            'RMSE on 5,000 extra 420 Hz histories including sustained slow contacts. Positive reductions indicate lower error relative to the first EXAMM-20 cell.', '',
            '| Output | EXAMM-19 | First EXAMM-20 | Refit | Reduction |','|---|---:|---:|---:|---:|']
    for i,k in enumerate(('Sliding','Rolling','Rebound','Recovery')):
        lines.append(f"| {k} | {slow['19'][i]:.7f} | {slow['first'][i]:.7f} | {slow['refit'][i]:.7f} | {100*(1-slow['refit'][i]/slow['first'][i]):+.2f}% |")
    parity=load(root/'web-parity.json')
    require(set(parity)=={'auger20','auger20fast','game20'},'Missing WebGPU replay')
    worst=max(x['max_error'] for x in [load(root/'d3d.json'),*parity.values()])
    require(worst<1e-4,'Cell replay mismatch')
    lines += ['',f'Largest absolute output difference from native replay across D3D11 and WebGPU was {worst:.3g}. This verifies the exported cell on short sequences. It does not verify a long rollout.', '',
              'The measurements apply to the Auger scene on this machine. The internal 1,200 Hz control isolates the change in integration and projection. Repeated tuning on the reference cases limits how far these scores generalize. See the [study notes](../README.md).','']
    return '\n'.join(lines)

FAST_HZ = 420
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path,nargs='?',default=here/'Results')
    parser.add_argument('--report-only',action='store_true',help='Write the report from existing raw data (default).')
    parser.add_argument('--verify',action='store_true',help='Fail if the saved report differs from the data.')
    args=parser.parse_args()
    path=args.directory/'Report.md'
    output=report(args.directory)
    if args.verify:
        require(path.read_text(encoding='utf8')==output,'Report out of date')
    else:
        path.write_text(output,encoding='utf8')
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    print(output)
