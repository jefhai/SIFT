"""Summarize Trial.cpp focus6 and the Solvers12 archive. Standard library only."""
import argparse
import csv
from collections import defaultdict
from html import escape
from math import ceil, isclose, isfinite, sqrt
from pathlib import Path
from statistics import mean, stdev
from xml.etree import ElementTree

ARCHIVE = Path(__file__).resolve().parents[3] / 'Documentation/Media/Solvers12'
FRESH = ['Grain', 'TRACE', 'EXAMM12', 'EXAMM13']
OLD = ['EXAMM'] + ['EXAMM' + str(i) for i in range(2, 12)]
LABEL = {'Grain': 'Grain GPU', 'TRACE': 'Compact TRACE', 'EXAMM': 'EXAMM'}
LABEL.update({f'EXAMM{i}': f'EXAMM-{i}' for i in range(2, 14)})
PHASES = {'mean_ms': 'Whole stroke', 'p95_ms': 'P95 frame', 'sweep_ms': 'Sweep', 'lift_ms': 'Lift'}
QUALITY = ['f074_pairs', 'f101_pairs', 'f184_pairs']
N = 1850398


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def mass(row):
    return int(row['grains']) == N and abs(float(row['mass_kg']) - 8.357806876919) < 1e-8


def load(folder, archived=False):
    models = OLD if archived else FRESH
    count = 3 if archived else 6
    groups = {}
    expected = {(m, r) for m in models for r in range(1, count + 1)}
    for field in ['summary', 'frames', 'quality']:
        group = defaultdict(list)
        for row in read(folder / (field + '.csv')):
            m = row['model']
            if archived and m not in models:
                continue
            group[m, int(row['repeat'])].append(row)
        require(set(group) == expected, field + ' has missing or unexpected trials')
        groups[field] = group
    results = []
    for m in models:
        for r in range(1, count + 1):
            key = (m, r)
            label = f'{m} run {r}'
            summary, frames, quality = (g[key] for g in groups.values())
            require(len(summary) == 1 and int(summary[0]['frames']) == 184 and mass(summary[0]),
                    label + ' invalid run summary or bed')
            summary = summary[0]
            slot = int(summary['slot'])
            if not archived:
                order = FRESH[(r-1)//2:] + FRESH[:(r-1)//2]
                if r % 2 == 0:
                    order.reverse()
                require(slot == order.index(m)+1, label + ' differs from focus6 order')
            require([int(f['frame']) for f in frames] == list(range(1, 185)), label + ' frame sequence')
            for f in frames:
                samples = int(f['frame'])*40//6 if m in ['EXAMM10','EXAMM11','EXAMM12','EXAMM13'] else 0
                require(int(f['slot']) == slot and int(f['samples_400hz']) == samples, label + ' clock or slot mismatch')
            ms = [float(f['gpu_ms']) for f in frames]
            require(all(isfinite(v) and v > 0 for v in ms), label + ' invalid time')
            avg, p95 = mean(ms), sorted(ms)[174]
            require(isclose(avg, float(summary['mean_gpu_ms']), abs_tol=1e-8)
                    and isclose(p95, float(summary['p95_gpu_ms']), abs_tol=1e-8), label + ' inconsistent timing summary')
            pairs = {}
            for q in quality:
                tag = q['snapshot']
                v = int(q['over_50pct'])
                require(tag not in pairs and mass(q) and 0 <= v <= int(q['overlapping_pairs']),
                        label + ' duplicate or invalid snapshot ' + tag)
                pairs[tag] = v
            require({'F074', 'F101', 'F184'} <= pairs.keys(), label + ' missing snapshot')
            results.append(dict(model=m, source='archive12' if archived else 'focus6', repeat=r, slot=slot,
                                mean_ms=avg, p95_ms=p95, sweep_ms=mean(ms[42:74]), lift_ms=mean(ms[74:100]),
                                f074_pairs=pairs['F074'], f101_pairs=pairs['F101'], f184_pairs=pairs['F184']))
    return results


def summarize(runs):
    rows = []
    for name in FRESH + OLD:
        group = [r for r in runs if r['model'] == name]
        rows.append(dict(model=name, source=group[0]['source'], repeats=len(group),
                         **{k: mean(r[k] for r in group) for k in [*PHASES, *QUALITY]}))
    return rows


def compare(runs):
    matched = {(r['model'],r['repeat']): r for r in runs if r['source'] == 'focus6'}
    pairs, stats = [], []
    for ref in ['TRACE', 'EXAMM12', 'Grain']:
        for k, label in PHASES.items():
            section = []
            for i in range(1, 7):
                a, b = matched[ref, i][k], matched['EXAMM13', i][k]
                section.append(dict(reference=ref, metric=k, repeat=i, reference_ms=a, examm13_ms=b,
                                    saved_ms=a-b, reduction_pct=100*(1-b/a), met_30pct=int(b <= .7*a)))
            pairs.extend(section)
            a = mean(x['reference_ms'] for x in section)
            b = mean(x['examm13_ms'] for x in section)
            # Three rotation blocks. Each contains a forward run and its reverse.
            blocks = [mean(p['saved_ms'] for p in section[j:j+2]) for j in (0,2,4)]
            margin = 4.30265272974946*stdev(blocks)/sqrt(3)
            stats.append(dict(reference=ref, metric=k, reference_ms=a, examm13_ms=b, saved_ms=a-b,
                              reduction_pct=100*(1-b/a), target_ms=.70*a, met_30pct=int(b<=.70*a),
                              runs_met=sum(x['met_30pct'] for x in section),
                              low95_saved_ms=a-b-margin, high95_saved_ms=a-b+margin))
    return pairs,stats


def pair_count(x):
    return f'{x:,.2f}'.rstrip('0').rstrip('.')


def svg_table(rows, primary):
    ink, muted, teal = '#122f3b', '#46606a', '#006d62'
    title = 'GPU time and severe grain overlaps'
    caption = ('Four solvers were rerun on the same scoop stroke. Eleven earlier results are shown separately. '
               'Contact counts are geometric checks. They do not establish physical accuracy.')
    doc = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 1106" width="1280" height="1106" '
           'role="img" aria-labelledby="title desc">',
           f'<title id="title">{title}</title><desc id="desc">{caption}</desc>',
           '<style>text{font-family:Arial,sans-serif;font-variant-numeric:tabular-nums}</style>']

    def box(x,y,w,h,color,r=0):
        doc.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}" rx="{r}"/>')

    def text(x,y,s,size=21,color=ink,bold=False,align='start'):
        doc.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" '
                   f'text-anchor="{align}">{escape(str(s))}</text>')

    box(0,0,1280,1106,'#f8faf9',16)
    text(36,43,'SIFT    /    FULL BED',18,teal,True)
    text(1244,43,'1,850,398 grains   •   12 slats   •   184 frames',19,muted,False,'end')
    text(36,96,title,40,ink,True)
    pct = primary['reduction_pct']
    result = f'{abs(pct):.1f}% ' + ('less' if pct >= 0 else 'more')
    text(36,137,f'EXAMM-13 used {result} mean GPU time than local TRACE. The target is a 30% reduction.',22,ink)
    box(34,161,1210,68,'#173945',8)
    text(52,203,'Solver',21,'#ffffff',True)
    text(280,190,'Mean GPU time',20,'#ffffff',True)
    text(280,214,'Lower is faster',17,'#bcd6d9')
    text(691,203,'Mean ms',19,'#ffffff',True,'end')
    text(798,203,'P95 ms',19,'#ffffff',True,'end')
    text(1035,189,'Severe pairs per snapshot',19,'#ffffff',True,'middle')
    cols = (954,1091,1220)
    for x,tag in zip(cols,['Sweep','Lift','Finish']):
        text(x,215,tag,17,'#bcd6d9',False,'end')
    text(44,265,'PAIRED RUNS    /    SIX REPEATS',18,teal,True)
    text(1230,265,'Dotted line marks 70% of the new TRACE mean',18,muted,False,'end')
    maximum = ceil(max(r['mean_ms'] for r in rows)/5)*5
    unit = 300/maximum
    for i,row in enumerate(rows):
        new = i < 4
        if i == 4:
            box(35,483,1208,2,'#c3d5d5')
            text(44,519,'ARCHIVE    /    THREE REPEATS',18,muted,True)
            text(1230,519,'Earlier session on the same stroke',18,muted,False,'end')
        m = row['model']
        y = 282+i*47 if new else 532+(i-4)*39
        h = 46 if new else 38
        highlight = m == 'EXAMM13'
        fill = '#d7eee8' if highlight else ('#edf2f2' if i%2==0 else '#f8faf9')
        box(35,y,1209,h,fill,4)
        baseline = y+int(h/2)+7
        color = teal if highlight else (ink if new else muted)
        text(51,baseline,LABEL[m],21,color,True)
        box(280,y+h/2-6,300,12,'#dce6e7',4)
        bar = teal if highlight else ('#ad591c' if m=='TRACE' else '#446b86' if new else '#8ea5af')
        box(280,y+h/2-6,row['mean_ms']*unit,12,bar,4)
        if new:
            x = 280+primary['target_ms']*unit
            doc.append(f'<path d="M{x:.2f},{y+3} v{h-6}" stroke="#173945" stroke-width="2" stroke-dasharray="3 3"/>')
        for x,key in [(691,'mean_ms'),(798,'p95_ms')]:
            text(x,baseline,f"{row[key]:.2f}",21,color,highlight,'end')
        for x,key in zip(cols,QUALITY):
            text(x,baseline,pair_count(row[key]),20,color,highlight,'end')
    box(35,981,1208,2,'#c3d5d5')
    text(42,1018,'Severe pairs overlap by more than half their combined radii. Counts are averages at frames 74, 101 and 184.',19,ink)
    text(42,1050,'GPU timings exclude rendering. P95 is averaged across runs. The chart covers one device, bed and scripted path.',19,muted)
    text(42,1081,'TRACE is SIFT’s compact implementation. Neither speed nor these overlap snapshots establish real-world accuracy.',19,muted)
    doc.append('</svg>')
    s = '\n'.join(doc)+'\n'
    ElementTree.fromstring(s)
    return s


def report(rows, stats):
    trace = [p for p in stats if p['reference']=='TRACE']
    headline = trace[0]
    goal = 'met' if headline['met_30pct'] else 'missed'
    msg = [
        '# EXAMM‑13 on the full bed',
        '',
        f"**EXAMM‑13 {goal} the 30% mean GPU time reduction target against compact TRACE.** "
        f"The six-run means were {headline['examm13_ms']:.2f} ms and {headline['reference_ms']:.2f} ms per frame. "
        f"The target was at most {headline['target_ms']:.2f} ms.",
        '',
        '![GPU timings and severe overlap counts](Comparison.svg)',
        '',
        '[All models](means.csv) · [Individual runs](runs.csv) · [Matched comparisons](paired.csv) · [Timing estimates](estimates.csv)',
        '',
        '## EXAMM‑13 relative to local TRACE',
        '',
        '| Metric | TRACE ms | EXAMM‑13 ms | Reduction | 30% target ms | Goal | Runs meeting goal | Saved ms, approximate 95% interval |',
        '|---|---:|---:|---:|---:|:---:|---:|---:|']
    for a in trace:
        msg.append(f"| {PHASES[a['metric']]} | {a['reference_ms']:.3f} | {a['examm13_ms']:.3f} | "
                   f"{a['reduction_pct']:.2f}% | {a['target_ms']:.3f} | {'Met' if a['met_30pct'] else 'Missed'} | "
                   f"{a['runs_met']}/6 | {a['saved_ms']:.3f} [{a['low95_saved_ms']:.3f}, {a['high95_saved_ms']:.3f}] |")
    msg += [
        '',
        'Each run uses the same 184-frame stroke. The sweep covers frames 43–74 and the lift covers 75–100. '
        'P95 is the mean of the six within-run 175th sorted frame times. Reductions use the ratio of the run means. '
        'A negative reduction indicates more GPU time. Goals use unrounded values.',
        '',
        'Saved milliseconds are TRACE minus EXAMM‑13 within each repeat. Each adjacent pair of repeats reverses the solver order. '
        'The interval uses Student’s t with two degrees of freedom on the three resulting block means. '
        'It assumes independent, approximately normal block means. With three blocks on one machine this is a rough indication '
        'of timing variation. The goal check uses the point estimate alone.',
        '',
        '## Matched cohort',
        '',
        '| Solver | Mean ms | P95 ms | Sweep ms | Lift ms | F074 severe | F101 severe | F184 severe |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows[:4]:
        msg.append('| '+LABEL[r['model']]+' | '+' | '.join([f'{r[k]:.3f}' for k in PHASES]+[pair_count(r[k]) for k in QUALITY])+' |')
    msg += [
        '',
        'A severe pair has a centre distance below half the sum of its two radii. Counts average all pairs in the full bed '
        'at the end of the sweep, the first hold frame after lifting and the end of the stroke. A zero at these checkpoints '
        'can miss a transient overlap. This measure differs from the share of carried mass with overlap above 10%.',
        '',
        '## Scope',
        '',
        'The four paired models share one device, 1,850,398 grains and one 12-slat development trajectory. '
        'The other eleven rows use three repeats from the earlier Solvers12 session and are excluded from paired comparisons. '
        'GPU timestamps exclude rendering and do not measure input latency. SIFT uses a compact local TRACE adaptation. '
        'These figures cannot be attributed to the authors’ released model. Neither the speed measurements nor these geometry '
        'checks validate accuracy against real material.',
        '']
    return '\n'.join(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('timing', type=Path)
    p.add_argument('output', type=Path)
    a=p.parse_args()
    runs = load(a.timing)+load(ARCHIVE, archived=True)
    means = summarize(runs)
    pairs, estimates = compare(runs)
    svg = svg_table(means, estimates[0])
    md = report(means, estimates)
    a.output.mkdir(exist_ok=True, parents=True)
    write(a.output/'means.csv', means)
    write(a.output/'runs.csv', runs)
    write(a.output/'paired.csv', pairs)
    write(a.output/'estimates.csv', estimates)
    (a.output/'Comparison.svg').write_text(svg, encoding='utf-8')
    (a.output/'README.md').write_text(md, encoding='utf-8')
    for r in estimates[:4]:
        print(PHASES[r['metric']], f"{r['reduction_pct']:.2f}% reduction", f"{r['runs_met']}/6 reached 30%")


if __name__=='__main__':
    main()
