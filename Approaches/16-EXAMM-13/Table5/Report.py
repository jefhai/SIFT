"""Table 5-style local GPU replay. Python 3.10+, standard library only.

Usage: python -B Report.py RUN_DIR RESULTS_DIR
The inputs are the six raw CSVs written by Measure.cpp and Paired.cpp, including warmups.
"""
import argparse
import csv
import hashlib
import math
from pathlib import Path
from statistics import fmean, median, pstdev

HERE = Path(__file__).resolve().parent
APPENDIX = HERE.parents[1] / "14-EXAMM-11" / "Authors" / "Results" / "appendix.csv"
N = {2: 30, 3: 100}
MODELS = ("MPM", "EXAMM13")
LABEL = {"MPM": "MPM reconstruction", "EXAMM13": "EXAMM-13"}
FILES = {"MPM": "MPM{}.csv", "EXAMM13": "EXAMM13-{}.csv"}
REPS = range(1, 6)
STEPS = 300
TIMES = ("wall_ms", "gpu_ms", "wall_s", "gpu_s")
ERRORS = ("rmse_with_seed", "rmse_future", "first_rmse", "final_rmse")
HEADER = ("model", "dim", "scene", "particles", "pass", "steps", *TIMES, *ERRORS, "outside")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def read(path, header=None):
    with path.open(encoding="utf-8-sig", newline="") as f:
        data = csv.DictReader(f, strict=True)
        if header:
            check(data.fieldnames == list(header), f"{path.name} has the wrong schema")
        for r in data:
            check(None not in r and all(r.values()), f"Malformed {path.name} row {data.line_num}")
            yield r


def write(path, rows, fields=None):
    with path.open("w", encoding="utf-8", newline="") as f:
        csvout = csv.DictWriter(f, fieldnames=fields or rows[0].keys(), lineterminator="\n")
        csvout.writeheader()
        csvout.writerows(rows)


def reference():
    expected = [(d, i) for d in N for i in range(1, N[d]+1)]
    truth = {}
    for path in (APPENDIX, HERE / "inputs.csv"):
        rows = list(read(path))
        check([(int(r["dim"]), int(r["scene"])) for r in rows] == expected,
              f"Missing, re-ordered or duplicate reference scenes in {path.name}")
        for key, row in zip(expected, rows):
            n = int(row["particles"])
            if path == APPENDIX:
                error = float(row["appendix"])
                check(n > 0 and 0 < error < 10, f"Invalid reference {key}")
                truth[key] = (n, error)
            else:
                check(n == truth[key][0] and int(row["frames"]) == STEPS+2,
                      f"Reference dimensions disagree at {key}")
    return truth


def load(path, model, dim, truth):
    # Measure.cpp rotates scene IDs 1 and 2 to the end of each complete pass.
    order = [(0, 1), (0, 2)] + [(p, i) for p in REPS for i in (*range(3, N[dim]+1), 1, 2)]
    return validate(path, model, dim, truth, order, list(read(path, HEADER)))


def validate(path, model, dim, truth, order, data):
    check(len(data) == len(order), f"{path.name} expected {len(order)} rows, got {len(data)}")
    rows = {}
    for k, ((p, i), row) in enumerate(zip(order, data), 2):
        where = f"{path.name} line {k}"
        n = truth[dim, i][0]
        check(row["model"] == model and tuple(int(row[c]) for c in HEADER[1:6])
              == (dim, i, n, p, STEPS), f"Unexpected method, pass, scene, N or steps at {where}")
        r = {x: float(row[x]) for x in TIMES + ERRORS}
        check(all(math.isfinite(v) and v >= 0 for v in r.values()) and all(r[x] > 0 for x in TIMES),
              f"Non-finite, negative or untimed row at {where}")
        for c in ("wall", "gpu"):
            check(math.isclose(r[c+"_ms"] * STEPS, r[c+"_s"] * 1000, rel_tol=1e-9),
                  f"Inconsistent {c} time units at {where}")
        check(math.isclose(r["rmse_with_seed"]*(STEPS+1), r["rmse_future"]*STEPS, rel_tol=1e-9)
              and r["first_rmse"] + r["final_rmse"] <= r["rmse_future"]*STEPS + 1e-9,
              f"Inconsistent RMSE at {where}")
        r["outside"] = int(row["outside"])
        check(0 <= r["outside"] <= n*STEPS, f"Invalid outside count at {where}")
        if p:
            rows[p, i] = r
    return rows


def summarize(d, cohort, ids, runs, truth):
    passes, scenes, summary, flags = [], [], [], []
    for model in MODELS:
        raw = runs[model]
        group = dict(dim=d, cohort=cohort, model=model)
        records = []
        for p in REPS:
            block = [raw[p, i] for i in ids]
            ref = [runs["MPM"][p, i] for i in ids]
            a = dict(group, repeat=p, scenes=len(ids))
            a.update((k, fmean(r[k] for r in block)) for k in TIMES+ERRORS)
            for c in ("wall", "gpu"):
                key = c + "_ms"
                a[c+"_speedup"] = fmean(r[key] for r in ref) / a[key]
            a["outside"] = sum(r["outside"] for r in block)
            passes.append(a)
            records.append(a)
        individual = []
        for i in ids:
            n, published = truth[d, i]
            block = [raw[p, i] for p in REPS]
            rec = dict(dim=d, model=model, scene=i, particles=n, primary=int(i >= 3))
            for key in TIMES+ERRORS:
                values = [r[key] for r in block]
                rec[key] = fmean(values)
                rec[key+"_sd"] = pstdev(values)
            rec["trace_appendix"] = published
            rec["rmse_delta"] = rec["rmse_with_seed"] - published
            rec["outside_total"] = sum(r["outside"] for r in block)
            rec["outside_max_run"] = max(r["outside"] for r in block)
            individual.append(rec)
            if cohort == "full":
                scenes.append(rec)
                for key in ("wall_ms", "gpu_ms"):
                    typical = median(r[key] for r in block)
                    for p in REPS:
                        value = raw[p, i][key]
                        if value > typical*2 or value < typical/2:
                            flags.append(dict(dim=d, model=model, scene=i, repeat=p,
                                              metric=key, value=value, median=typical))
        s = dict(group, scenes=len(ids), repeats=len(REPS), trajectories=len(ids)*len(REPS))
        for key in (*TIMES, "wall_speedup", "gpu_speedup", *ERRORS):
            v = [a[key] for a in records]
            s[key] = fmean(v)
            s[key+"_sd"] = pstdev(v)
            if key in TIMES+ERRORS:
                s[key+"_scene_sd"] = pstdev(r[key] for r in individual)
        s["trace_appendix"] = fmean(a["trace_appendix"] for a in individual)
        s["rmse_change_pct"] = 100*(s["rmse_with_seed"]/s["trace_appendix"]-1)
        s["outside_total"] = sum(r["outside_total"] for r in individual)
        s["observations"] = STEPS*len(REPS)*sum(r["particles"] for r in individual)
        s["outside_scenes"] = sum(r["outside_total"] > 0 for r in individual)
        s["outside_pct"] = 100*s["outside_total"]/s["observations"]
        summary.append(s)
    return summary, passes, scenes, flags


def paired(path, truth):
    """Require alternating order within each scene and both warmup pairs."""
    data = list(read(path, HEADER))
    totals = []
    offset = 0
    for d, count in N.items():
        order = [(0, 1), (0, 2)] + [(1, i) for i in (*range(3, count+1), 1, 2)]
        runs = {}
        for slot, model in enumerate(MODELS):
            block = [data[offset + 2*k + (slot ^ (k % 2))] for k in range(len(order))]
            runs[model] = validate(path, model, d, truth, order, block)
        offset += 2*len(order)
        for cohort, first in (("primary", 3), ("full", 1)):
            ids = range(first, count+1)
            for model in MODELS:
                block = [runs[model][1, i] for i in ids]
                r = dict(dim=d, cohort=cohort, model=model, scenes=len(ids))
                r.update((k, fmean(v[k] for v in block)) for k in TIMES+ERRORS)
                for clock in ("wall", "gpu"):
                    k = clock + "_ms"
                    r[clock+"_speedup"] = fmean(runs["MPM"][1, i][k] for i in ids) / r[k]
                r["outside_total"] = sum(v["outside"] for v in block)
                totals.append(r)
    check(offset == len(data), "Unexpected extra audit rows")
    return totals


def pm(row, key, digits=4):
    return f"{row[key]:.{digits}f} ± {row[key+'_sd']:.{digits}f}"


def markdown(summary, flags, audit, warm):
    lines = [
        "# EXAMM-13 and reconstructed MPM on Sand",
        "",
        "These are local D3D11 measurements. The [published Table 5](https://arxiv.org/html/2609.02991v2#S4.T5) "
        "used an RTX 4090. The exact timing configuration of the original MPM run remains unverified. "
        "All speedups here use local MPM as the baseline.",
        "",
        "![Local timing and position error](Timing.svg)",
        "",
        "[Summary](summary.csv) · [Five passes](passes.csv) · [Individual scenes](scenes.csv) · "
        "[Timing flags](outliers.csv) · [Source digests](sources.csv)",
        "",
        "## Synchronized wall time",
        "",
        "Pass zero warms up on scenes 1 and 2 only. Each measured pass runs scenes 3 through the last ID, then 1 and 2. "
        "The primary subset excludes the two warmup IDs in each dimension. The full split uses all measured IDs. "
        "Both summaries exclude the actual warmup observations.",
        "",
        "| Split | Dataset | Method | ms per prediction | s per trajectory | Speedup over local MPM |",
        "|---|---|---|---:|---:|---:|",
    ]
    for r in summary:
        lines.append(f"| {r['cohort']} | {r['dim']}D · {r['scenes']} | {LABEL[r['model']]} | "
                     f"{pm(r, 'wall_ms')} | {pm(r, 'wall_s')} | {pm(r, 'wall_speedup', 3)}× |")
    lines.extend([
        "",
        "Each cell gives the mean and population standard deviation across five passes. Within a pass every scene "
        "has equal weight. For each speedup, divide the MPM pass mean by the corresponding model pass mean, "
        "then summarize the five ratios. A value below 1× means the model took longer. Each trajectory has "
        "300 predictions. Per-prediction time is the trajectory total divided by 300.",
        "",
        "The wall interval includes reset, simulation, a blocking readback of the complete forecast and a host copy. "
        "It excludes solver construction, input loading, error scoring and rendering. Device timestamps enclose "
        "simulation only. The table below also reports spread across scene means, which measures variation with "
        "the initial conditions separately from variation across passes.",
        "",
        "## Device time and scene variation",
        "",
        "| Split | Dataset | Method | GPU ms per prediction | GPU speedup | Wall SD across scenes, ms | GPU SD across scenes, ms |",
        "|---|---|---|---:|---:|---:|---:|",
    ])
    for r in summary:
        lines.append(f"| {r['cohort']} | {r['dim']}D | {LABEL[r['model']]} | {pm(r, 'gpu_ms')} | "
                     f"{pm(r, 'gpu_speedup', 3)}× | {r['wall_ms_scene_sd']:.4f} | {r['gpu_ms_scene_sd']:.4f} |")
    lines.extend([
        "",
        f"We flagged {len(flags)} timing values below half or above twice the same method and scene’s median "
        "for that clock. Every measured observation remains in the tables. The two clocks can flag the same run.",
        "",
        "## Accuracy and excursions",
        "",
        "| Split | Dataset | Method | Seeded RMSE | Future RMSE | Published TRACE | Change vs TRACE | Outside observations | Affected scenes |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for r in summary:
        lines.append(f"| {r['cohort']} | {r['dim']}D | {LABEL[r['model']]} | {r['rmse_with_seed']:.5f} | "
                     f"{r['rmse_future']:.5f} | {r['trace_appendix']:.5f} | {r['rmse_change_pct']:+.2f}% | "
                     f"{r['outside_total']:,} / {r['observations']:,} | {r['outside_scenes']} / {r['scenes']} |")
    lines.extend([
        "",
        "At each predicted state the score is the square root of the mean squared Euclidean position error over particles, "
        "in dataset coordinate units. The future score averages 300 states. The seeded score includes the initial known "
        "position at zero error, giving 301 states. Positive change means higher seeded error than the mean of the "
        "matching rounded TRACE results in [Table A.3](https://arxiv.org/html/2609.02991v2#A1.T3) "
        "or [Table A.4](https://arxiv.org/html/2609.02991v2#A1.T4). "
        "This comparison uses published values without running TRACE locally.",
        "",
        "An outside observation counts a particle centre beyond any box face by more than 0.00001 coordinate units "
        "at one predicted frame. Counts accumulate across all five measured repetitions and can include the same ID "
        "many times. A scene is affected if any repetition crosses that threshold. This diagnostic does not count "
        "pair overlap or crossings between recorded states.",
    ])
    lines += ["", "## Interleaved timing checks", "",
              "Each audit pairs the two solvers within each scene. Odd IDs start with MPM and even IDs start "
              "with EXAMM-13. Each audit is one pass. The second also runs three untimed predictions on each "
              "new device and resets its state before timing. The ratio divides the two mean wall times. "
              "[Paired](paired.csv) · [Paired with device warmup](warm.csv)", "",
              "| Device | Split | Dataset | Method | Wall ms/frame | Wall s/trajectory | GPU ms/frame | vs MPM | Seeded RMSE |",
              "|---|---|---|---|---:|---:|---:|---:|---:|"]
    for tag, block in (("Fresh", audit), ("Warmed", warm)):
        for r in block:
            lines.append(f"| {tag} | {r['cohort']} | {r['dim']}D | {LABEL[r['model']]} | {r['wall_ms']:.4f} | "
                         f"{r['wall_s']:.4f} | {r['gpu_ms']:.4f} | {r['wall_speedup']:.3f}× | {r['rmse_with_seed']:.5f} |")
    return "\n".join(lines)+"\n"


def chart(summary):
    """Pair headline timing and accuracy so a fast inaccurate run stays visible."""
    rows = {(a["dim"], a["model"]): a for a in summary if a["cohort"] == "primary"}
    dark, muted, line = "#173740", "#48626c", "#cddddd"
    colors = {"MPM": "#52738b", "EXAMM13": "#00756a", "TRACE": "#a45325"}
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1220" height="750" viewBox="0 0 1220 750" role="img">',
        '<title>Local Sand rollout timing and trajectory accuracy</title>',
        '<desc>Primary subset. Bars compare synchronized time for the local MPM reconstruction '
        'and EXAMM-13. The accuracy panel includes published TRACE scores.</desc>',
        '<rect width="1220" height="750" fill="#f2f6f5"/>',
        '<g font-family="Segoe UI,Arial,sans-serif" fill="#173740">',
    ]

    def text(x, y, label, size=17, color=dark, weight=400, anchor="start"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                     f'font-weight="{weight}" text-anchor="{anchor}">{label}</text>')

    def rect(x, y, width, height, fill, rounding=0):
        parts.append(f'<rect x="{x}" y="{y}" width="{width:.3f}" height="{height}" '
                     f'rx="{rounding}" fill="{fill}"/>')

    text(42, 41, "SIFT   /   EXAMM-13     •     SAND BENCHMARK", 16, colors["EXAMM13"], 700)
    text(42, 86, "How fast and how accurate are 300 predictions?", 35, weight=700)
    text(42, 118, "Primary subset   ·   Five measured passes   ·   Shorter bars indicate lower time or lower error.", 19, muted)
    for d, x in ((2, 40), (3, 622)):
        m, e = (rows[d, label] for label in MODELS)
        rect(x, 148, 558, 505, "#ffffff", 15)
        left = x + 25
        end = x + 532
        text(left, 192, f"{d}D-Sand", 29, weight=700)
        text(end, 190, f"{m['scenes']} scenes", 18, muted, anchor="end")
        text(left, 234, "Wall time per prediction · ms", 19, weight=600)
        labels = ("Local MPM", "EXAMM-13", "TRACE¹")
        for y, values, width, digits in (
            (268, [m["wall_ms"], e["wall_ms"]], 282, 4),
            (483, [m["rmse_with_seed"], e["rmse_with_seed"], e["trace_appendix"]], 282, 5),
        ):
            high = max(values) or 1
            for j, value in enumerate(values):
                yy = y + j * 42
                text(left, yy+6, labels[j], 17, muted)
                rect(x+146, yy-9, width, 18, "#edf2f2", 3)
                rect(x+146, yy-9, width*value/high, 18, colors[(*MODELS, "TRACE")[j]], 3)
                text(end, yy+6, f"{value:.{digits}f}", 17, weight=600, anchor="end")
        text(left, 366, f"{e['wall_speedup']:.2f}×", 34, colors["EXAMM13"], 700)
        text(left, 394, "Mean ratio of local MPM time to EXAMM-13 time", 17, muted)
        rect(left, 414, 507, 1, line)
        text(left, 450, "Mean position RMSE · dataset units", 19, weight=600)
        text(left, 622, f"EXAMM-13 error vs TRACE¹    {e['rmse_change_pct']:+.1f}%", 18, weight=600)
    text(42, 690, "¹ TRACE errors use the published appendix rows for the same scene IDs. Timing uses only the two local implementations.", 16, muted)
    text(42, 718, "Each panel starts at zero with an independent scale. Errors include the known starting position. See the report for variation.", 16, muted)
    parts.append("</g></svg>")
    return "\n".join(parts)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    truth = reference()
    sources = [APPENDIX, HERE / "inputs.csv"]
    info = {}
    for d in N:
        info[d] = {}
        for model, name in FILES.items():
            source = args.runs / name.format(d)
            info[d][model] = load(source, model, d, truth)
            sources.append(source)

    summary, passes, scenes, flags = [], [], [], []
    for cohort, first_id in (("primary", 3), ("full", 1)):
        for d, count in N.items():
            blocks = summarize(d, cohort, range(first_id, count+1), info[d], truth)
            for target, block in zip((summary, passes, scenes, flags), blocks):
                target.extend(block)
    check(len(summary) == 8 and len(passes) == 40 and len(scenes) == 260, "Incomplete aggregate")
    sources.extend([args.runs / "Paired.csv", args.runs / "Warm.csv"])
    audit, warm = (paired(path, truth) for path in sources[-2:])
    out = args.results
    out.mkdir(parents=True, exist_ok=True)
    for name, data in (("summary", summary), ("passes", passes), ("scenes", scenes)):
        write(out / (name+".csv"), data)
    write(out / "paired.csv", audit)
    write(out / "warm.csv", warm)
    write(out / "outliers.csv", flags, ("dim", "model", "scene", "repeat", "metric", "value", "median"))
    write(out / "sources.csv", [dict(file=p.name, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                                 for p in sources])
    (out / "Report.md").write_text(markdown(summary, flags, audit, warm), encoding="utf-8", newline="\n")
    (out / "Timing.svg").write_text(chart(summary), encoding="utf-8", newline="\n")
    for row in summary:
        print(row["cohort"], row["dim"], row["model"], "ms", round(row["wall_ms"], 6),
              "ratio", round(row["wall_speedup"], 4), "RMSE", round(row["rmse_with_seed"], 6),
              "outside", row["outside_total"])


if __name__ == "__main__":
    main()
