"""Validate and summarize one completed dense monitor CSV. No solver invocation."""
import argparse
import csv
from math import isfinite
from pathlib import Path
from statistics import mean


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def check(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        data = list(csv.DictReader(f))
    models = list(dict.fromkeys(r['model'] for r in data))
    expected = {'EXAMM9', 'EXAMM8', 'TRACE'}
    require(set(models) in (expected, expected | {'Grain'}) or
            (len(models) == 1 and models[0] in expected | {'Grain'}),
            'Expected the diagnostic runs or a single solver')
    for model in models:
        rows = [r for r in data if r['model'] == model]
        require(len(rows) == 368, 'Incomplete run for ' + model)
        for step, r in enumerate(rows, 1):
            name = model + ' step ' + str(step)
            require(all(isfinite(float(v)) for k, v in r.items() if k != 'model'), 'Nonfinite ' + name)
            require((int(r['step']), int(r['frame']), int(r['half'])) ==
                    (step, (step+1)//2, 1+(step-1)%2) and abs(float(r['t_seconds'])-step/120)<1e-10,
                    'Incorrect time sequence ' + name)
            require(int(r['cpu_checked']) == (step in [148, 202, 368]), 'Missing CPU check ' + name)
            require(0 <= int(r['above75']) <= 1850398 and
                    0 <= int(r['over_50pct']) <= int(r['overlapping_pairs']), 'Invalid counts ' + name)
            floor, side, leaks = (int(r[k]) for k in ['floor_leaks', 'side_leaks', 'leaks'])
            require(0 <= min(floor,side) and max(floor,side) <= leaks <= min(1850398,floor+side),
                    'Invalid tray counts ' + name)
            frac = float(r['max_overlap_fraction'])
            require(0 <= frac <= 1 and (frac >= .5-2e-6 if int(r['over_50pct']) else frac <= .5+2e-6),
                    'Peak fraction contradicts severe count ' + name)
            require(float(r['max_overlap_um']) >= 0 and float(r['max_leak_um']) >= 0, 'Negative depth ' + name)
        print(model, '368 steps')
        for key in ['over_50pct','max_overlap_fraction','max_overlap_um','leaks','max_leak_um','above75']:
            values = [float(row[key]) for row in rows]
            idx = values.index(max(values))
            print(f'  {key:22s} max {values[idx]:.7g} at step {idx+1}, mean {mean(values):.7g}, '
                  f'final {values[-1]:.7g}, nonzero steps {sum(v>0 for v in values)}')
    print('All monitored step records are consistent.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=Path)
    check(parser.parse_args().csv)
