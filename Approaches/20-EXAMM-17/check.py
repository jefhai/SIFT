"""Development regression limits. These are not pre-registered validation criteria."""
from pathlib import Path
import csv
import math

root = Path(__file__).resolve().parent
def load(file):
    with (root / file).open(newline='', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

def lookup(rows, case, surface, t):
    row, = [r for r in rows if r['case'] == case and r['surface'] == surface and float(r['t']) == t]
    if int(row['n']) != (7557 if case == 'cone' else 5043):
        raise ValueError('Grain count changed')
    return row

def main():
    gpu = [r for r in load('Results/gpu.csv') if r['model'] == 'EXAMM-17']
    dem = [r for r in load('Reference/dem.csv') if int(r['hz']) == 24000 and float(r['kScale']) == 1]
    impact = load('Results/impact.csv')
    bed = load('Results/bed.csv')
    if len({r['wgsl_sha256'] for r in impact+bed}) != 1 or len(impact) != 24:
        raise ValueError('Missing or inconsistent surface and bed runs')
    errors = []
    def test(label, value, limit):
        ok = math.isfinite(value) and 0 <= value <= limit
        print(f"{'PASS' if ok else 'FAIL'} | {label:38} | {value:10.5f} <= {limit:g}")
        if not ok:
            errors.append(label)
    for surface in ('bare','mat'):
        drops = [r for r in impact if r['surface'] == surface and r['test'] == 'drop']
        if sorted(float(r['requested']) for r in drops) != [0,.05,.2,.45,.8,1]:
            raise ValueError('Incomplete coefficient sweep')
        test(surface+' restitution max absolute error',
             max(abs(float(r['e_velocity'])-float(r['requested'])) for r in drops), .05)
        for case, t in [('cone',4),('pour',3)]:
            model, ref = (lookup(table,case,surface,t) for table in (gpu,dem))
            label = surface+' '+case+' '
            if case == 'cone':
                test(label+'slope error (deg)', abs(float(model['angle'])-float(ref['angle'])), 3)
            for key in ('r90','top99'):
                test(label+key+' error (%)',100*abs(float(model[key])/float(ref[key])-1), 5 if case=='cone' else 20)
            test(label+'last-second RMS drift (mm)',float(lookup(gpu,case,surface,10)['creep']),.1)
    for job, duration in [('idle_120k',4),('drive_120k',4),('idle_300k',2)]:
        rows = [r for r in bed if r['job'] == job]
        if len(rows) != duration*10+4 or float(rows[-1]['time_s']) != duration:
            raise ValueError('Incomplete basin test '+job)
        if job.startswith('idle'):
            test(job+' escapes',max(int(r['escaped_grains']) for r in rows),0)
        else:
            test(job+' mat occupancy shortfall',max(0,1-int(rows[-1]['near_mat_surface'])),0)
        test(job+' peak dropped contacts',max(int(r['dropped_directed_contacts']) for r in rows),0)
    return int(bool(errors))

if __name__ == '__main__':
    raise SystemExit(main())
