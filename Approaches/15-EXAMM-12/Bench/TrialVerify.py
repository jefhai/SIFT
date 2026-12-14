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
    expected = {'Grain', 'TRACE', 'EXAMM10', 'EXAMM11', 'EXAMM12'}
    require(set(models) in (expected,) or
            (len(models) == 1 and models[0] in expected|{'EXAMM9'}),
            'Expected the diagnostic runs or a single solver')
    require(data and set(r['native'] for r in data) in ({'0'}, {'1'}), 'Mixed monitor types')
    native = bool(int(data[0]['native']))
    if native:
        require(models in (['EXAMM10'],['EXAMM11'],['EXAMM12']), 'Expected a 400 Hz monitor')
    length = 1226 if native else 368
    checks = [493,673,1226] if native else [148,202,368]
    for model in models:
        rows = [r for r in data if r['model'] == model]
        require(len(rows) == length, 'Incomplete run for ' + model)
        for step, r in enumerate(rows, 1):
            name = model + ' step ' + str(step)
            require(all(isfinite(float(v)) for k, v in r.items() if k != 'model'), 'Nonfinite ' + name)
            tick = (step*6+4)//5 if native else step*4
            samples = tick*5//6 if model in ('EXAMM10','EXAMM11','EXAMM12') else 0
            state = samples/400 if samples else tick/480
            require((int(r['step']),int(r['frame']),int(r['half'])) ==
                    (step,(tick+7)//8,1+(tick-1)%8//4), 'Incorrect step sequence ' + name)
            require(int(r['input_tick'])==tick and int(r['samples_400hz'])==samples and
                    abs(float(r['t_seconds'])-tick/480)<1e-10 and
                    abs(float(r['state_seconds'])-state)<1e-10, 'Incorrect clock ' + name)
            require(int(r['cpu_checked']) == (step in checks), 'Missing CPU check ' + name)
            require(0 <= int(r['above75']) <= 1850398 and
                    0 <= int(r['over_50pct']) <= int(r['overlapping_pairs']), 'Invalid counts ' + name)
            floor, side, leaks = (int(r[k]) for k in ['floor_leaks', 'side_leaks', 'leaks'])
            require(0 <= min(floor,side) and max(floor,side) <= leaks <= min(1850398,floor+side),
                    'Invalid tray counts ' + name)
            frac = float(r['max_overlap_fraction'])
            require(0 <= frac <= 1 and (frac >= .5-2e-6 if int(r['over_50pct']) else frac <= .5+2e-6),
                    'Peak fraction contradicts severe count ' + name)
            require(float(r['max_overlap_um']) >= 0 and float(r['max_leak_um']) >= 0, 'Negative depth ' + name)
        print(model, length, 'steps')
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
