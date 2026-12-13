"""Validate the EXAMM - 10 trial captures and regenerate the SVG and tables."""
from argparse import ArgumentParser
import csv
from html import escape
from math import isclose, isfinite
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree

BASE = Path(__file__).resolve().parent
MODELS = ['Grain', 'TRACE', 'EXAMM'] + ['EXAMM' + str(i) for i in range(2, 11)]
LABELS = dict(zip(MODELS, ['Grain GPU', 'TRACE', 'EXAMM'] + ['EXAMM - ' + str(i) for i in range(2, 11)]))
FOCUS = ['Grain', 'TRACE', 'EXAMM9', 'EXAMM10']
VARIANTS = ['Hybrid', 'DEM', 'MPM']
FIELDS = ('summary', 'frames', 'quality', 'host')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def save(path, rows):
    with path.open('w', newline='', encoding='utf8') as stream:
        writer = csv.DictWriter(stream, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def check_mass(row):
    return (int(row['grains']) == 1850398 and
            abs(float(row['mass_kg']) - 8.357806876919) < 1e-9)


def validate(data):
    reported = {row['model'] for row in data['summary']}
    models = next((g for g in (MODELS, FOCUS, VARIANTS) if set(g) == reported), None)
    require(models, 'Expected a 12-solver, four-solver or three-variant capture')
    step = 1 if models == VARIANTS else 3
    n = len(models)
    lengths = dict(summary=n*3, frames=n*552, quality=n*13, host=n*552)
    for key, size in lengths.items():
        require(len(data[key]) == size, f'Expected {size} rows in {key}.csv')
    runs = []
    for m, name in enumerate(models):
        for rep in (1, 2, 3):
            label = f'{name} run {rep}'

            def select(key):
                return [r for r in data[key] if r['model'] == name and int(r['repeat']) == rep]

            summary, = select('summary')
            slot = 1 + (m - step*(rep-1)) % n
            require(check_mass(summary) and int(summary['slot']) == slot and
                    int(summary['frames']) == 184, label + ' unexpected order, mass or duration')
            frames, host = select('frames'), select('host')
            for group in [frames, host]:
                require([int(v['frame']) for v in group] == list(range(1, 185)),
                        label + ' incomplete or misordered frames')
            gpu, submit, elapsed = [], [], []
            for frame, clock in zip(frames, host):
                samples = int(frame['frame'])*40//6 if name == 'EXAMM10' or name in VARIANTS else 0
                require(int(frame['examm10_samples']) == samples, label + ' transition count mismatch')
                ms = float(frame['gpu_ms'])
                a, b, hz = [int(clock[k]) for k in ['start_tick', 'end_tick', 'frequency_hz']]
                require(int(frame['slot']) == slot and b > a and hz > 0 and isfinite(ms) and
                        isclose(ms, 1000*(b-a)/hz, rel_tol=1e-10), label + ' timestamp mismatch')
                t, w = float(clock['submit_ms']), float(clock['through_wait_ms'])
                require(0 <= t <= w and isfinite(w), label + ' invalid host clock')
                gpu.append(ms)
                submit.append(t)
                elapsed.append(w)
            avg, p95 = mean(gpu), sorted(gpu)[174]
            require(abs(avg - float(summary['mean_gpu_ms'])) < 1e-8 and
                    abs(p95 - float(summary['p95_gpu_ms'])) < 1e-8, label + ' timing summary mismatch')
            records = select('quality')
            sample = {r['snapshot']: r for r in records}
            points = [1, 17, 42, 74, 101, 124, 184] if rep == 1 else [74, 101, 184]
            require([v['snapshot'] for v in records] == [f'F{x:03}' for x in points],
                    label + ' missing or repeated checkpoint')
            for row in records:
                require(check_mass(row) and all(isfinite(float(v)) for k, v in row.items()
                        if k not in ('model', 'snapshot')), label + ' invalid snapshot')
                require(0 <= int(row['over_50pct']) <= int(row['overlapping_pairs']) and
                        0 <= float(row['max_overlap_fraction']) <= 1 and
                        0 <= int(row['above75']) <= 1850398 and 0 <= int(row['leaks']) <= 1850398,
                        label + ' invalid quality count')
            runs.append(dict(model=name, repeat=rep, mean_ms=avg, p95_ms=p95,
                             dig_pairs=int(sample['F074']['over_50pct']),
                             lift=int(sample['F101']['above75']),
                             after_pairs=int(sample['F184']['over_50pct']),
                             intrusions=int(sample['F184']['leaks']),
                             submit_ms=mean(submit), submit_p95_ms=sorted(submit)[174],
                             through_wait_ms=mean(elapsed)))
    rows = [dict(model=name, **{k: mean(r[k] for r in runs if r['model'] == name)
                                 for k in list(runs[0])[2:]}) for name in models]
    return runs, rows


def render(rows):
    dark, muted, divider = '#112E35', '#435F63', '#C5D5D4'
    variants = [r['model'] for r in rows] == VARIANTS
    title = ('EXAMM - 10 training variants on one stroke' if variants
             else f'One scoop stroke across {len(rows)} GPU solvers')
    height = 342 + 52*len(rows)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="{height}" '
           f'viewBox="0 0 1220 {height}" role="img" aria-labelledby="title desc" '
           'font-family="Arial, Helvetica, sans-serif">',
           f'<title id="title">{title}</title>',
           '<desc id="desc">Three-run means of solver time and its within-run 95th percentile, '
           'lift counts, severe overlaps and tray intrusions. Exact results are in means.csv.</desc>']

    def rect(x, y, w, h, color, radius=0):
        svg.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" rx="{radius}" fill="{color}"/>')

    def text(x, y, value, size=21, color=dark, weight=400, align='start'):
        svg.append(f'<text x="{x}" y="{y}" text-anchor="{align}" font-size="{size}" '
                   f'font-weight="{weight}" fill="{color}">{escape(str(value))}</text>')

    def count(v):
        return '<1' if 0 < v < 1 else f'{v:,.0f}'

    rect(0, 0, 1220, height, '#F8FAF9')
    rect(0, 0, 1220, 9, '#086B65')
    text(34, 59, title, 35, dark, 700)
    text(1186, 58, 'D3D11  /  3 runs per solver', 21, muted, 700, 'end')
    text(34, 96, '1,850,398 grains    ·    12 slats    ·    184 frames per run    ·    60 simulated frames per second', 22, muted)
    rect(34, 119, 1152, 2, divider)
    text(34, 159, 'Solver', 22, dark, 700)
    text(202, 159, 'GPU time', 22, dark, 700)
    text(202, 187, 'ms per frame', 19, muted)
    for x, hdr, detail in [(509, 'GPU p95', 'ms'), (705, 'Lift', 'above 75 mm'),
                           (1004, 'Severe overlaps', 'pairs'),
                           (1186, 'Tray', 'intrusions')]:
        text(x, 159, hdr, 22, dark, 700, 'end')
        if detail != 'pairs':
            text(x, 187, detail, 19, muted, 400, 'end')
    text(864, 187, 'dig', 19, muted, 400, 'end')
    text(1004, 187, 'after tip', 19, muted, 400, 'end')
    for i, r in enumerate(rows):
        y = 225 + 52*i
        target = r['model'] in ('EXAMM10', 'DEM')
        control = r['model'] in ('Grain', 'TRACE')
        accent = '#9D381E' if target else ['#265490', '#78468C'][i] if control else '#076760'
        fill = '#EAF0F8' if control else '#F9E5DB' if target else '#EDF2F1' if i%2 == 0 else '#F8FAF9'
        rect(18, y-25, 1184, 50, fill, 5)
        text(34, y+8, LABELS.get(r['model'], r['model']), 22, accent, 700)
        for x, w, key, end, value in [(202, 107, 'mean_ms', 395, f"{r['mean_ms']:.2f}"),
                                      (540, 72, 'lift', 705, f"{r['lift']:,.0f}")]:
            limit = max(v[key] for v in rows)
            rect(x, y-7, w, 14, '#D4E1E0', 4)
            if r[key] > 0:
                rect(x, y-7, w*r[key]/limit, 14, accent, 4)
            text(end, y+8, value, 22, dark, 700, 'end')
        text(509, y+8, f"{r['p95_ms']:.2f}", 21, muted, 400, 'end')
        for end, key in [(864, 'dig_pairs'), (1004, 'after_pairs'), (1186, 'intrusions')]:
            text(end, y+8, count(r[key]), 22, dark, 400, 'end')
    rect(34, height-126, 1152, 2, divider)
    text(34, height-91, 'Times exclude rendering. ' +
         ('All variants use the 400 Hz solver.' if variants else 'TRACE is the local compact model. EXAMM - 10 uses DEM.') +
         ' Lift includes airborne grains.', 20, muted)
    text(34, height-58, 'Severe overlap exceeds half the sum of two grain radii. Tray intrusions exceed 1 µm after tipping.', 20, muted)
    text(34, height-25, 'Counts are rounded means. A nonzero mean below one is shown as <1.', 20, muted)
    result = '\n'.join(svg + ['</svg>', ''])
    ElementTree.fromstring(result)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path, nargs='?', default=BASE)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    data = {key: read(args.input/(key + '.csv')) for key in FIELDS}
    runs, rows = validate(data)
    if not args.out:
        args.out = BASE / 'Variants' if rows[0]['model'] == 'Hybrid' else BASE
    svg = render(rows)
    args.out.mkdir(exist_ok=True, parents=True)
    for k, values in dict(data, runs=runs, means=rows).items():
        save(args.out/(k + '.csv'), values)
    (args.out/'Comparison.svg').write_text(svg, encoding='utf8')
    n = len(rows)
    print(f'Verified {3*n} runs, {552*n:,} raw GPU intervals and {13*n} full-bed snapshots.')
    for row in rows:
        print(f"{row['model']:8s} GPU {row['mean_ms']:7.3f} ms  submit {row['submit_ms']:7.3f} ms  "
              f"through wait {row['through_wait_ms']:7.3f} ms")


if __name__ == '__main__':
    main()
