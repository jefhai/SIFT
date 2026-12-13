"""Combine completed frame logs into an auditable report. Python 3.10+."""
import argparse
import csv
import math
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path
from html import escape

HERE = Path(__file__).resolve().parent
names = {"Grain": "Grain GPU", "TRACE": "TRACE", "EXAMM8": "EXAMM - 8", "EXAMM9": "EXAMM - 9"}
colors = {"Grain": "#3369ad", "TRACE": "#c04d0e", "EXAMM8": "#8858a4", "EXAMM9": "#007565"}
ink = "#123044"


def frames(files, models, equal=False):
    rows, groups = [], {}
    for path in files:
        with path.open(encoding="utf-8-sig", newline="") as fp:
            data = list(csv.DictReader(fp))
        if not data or (rows and data[0].keys() != rows[0].keys()):
            raise ValueError(f"Empty or mismatched file {path}")
        rows.extend(data)
    for raw in rows:
        key = raw["model"], int(raw["slats"]), int(raw["shake"])
        row = {k: float(v) for k, v in raw.items() if k != "model" and v}
        assert all(math.isfinite(v) for v in row.values())
        groups.setdefault(key, []).append(row)
    assert set(groups) == {(m, n, s) for m in models for n in [12, 21] for s in [0, 1]}, "Unexpected models"
    for series in groups.values():
        assert [r["frame"] for r in series] == list(range(-int(equal), 151)), "Incomplete or duplicate stroke"
        if equal:
            assert all(r["cohort"] == 10316 and abs(r["initial_g"] - 44.96949464611) < 1e-6 for r in series)
            assert series[0]["held_fraction"] == 1
        else:
            assert all(r["gpu_ms"] > 0 for r in series[1:])
    return rows, groups


def archive(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def pct(r, series, equal):
    if equal:
        return r["held_fraction"] * 100
    return 100 * r["held_g"] / series[0]["mass_g"] if series[0]["mass_g"] else None


def pct_label(value):
    return "—" if value is None else f"{value:.2f}%"


def chart(models, group, equal):
    title = "Equal load" if equal else "After excavation"
    detail = ("Share of the same 44.97 g load in the basket after the initial lift"
              if equal else "Share of each run’s initial basket load still in the basket")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="756" viewBox="0 0 1060 756" role="img" aria-labelledby="title desc">',
           f'<title id="title">{title}</title><desc id="desc">{detail}. Hold and shake across 12 and 21 slats. Values in adjacent tables.</desc>',
           '<rect width="1060" height="756" fill="#fff"/>',
           '<g font-family="Arial, Helvetica, sans-serif">']
    def text(x, y, content, size=17, color=ink, bold=False, anchor="start"):
        svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(content)}</text>')
    def line(x, y, x2, y2, color, width=1):
        svg.append(f'<path d="M{x},{y}L{x2},{y2}" stroke="{color}" stroke-width="{width}"/>')
    text(34, 42, title, 30, bold=True)
    text(34, 73, detail, 19)
    for i, m in enumerate(models):
        x = 36 + 213*i
        line(x, 104, x+36, 104, colors[m], 4)
        text(x+46, 110, names[m], 19, bold=True)
    for row, bars in enumerate((12, 21)):
        for shake in [0, 1]:
            x, y, w, h = 78+514*shake, 172+283*row, 426, 208
            text(x, y-16, f"{bars} slats   /   " + ("Shake" if shake else "Hold"), 20, bold=True)
            if shake:
                svg.append(f'<rect x="{x+.8*w}" y="{y}" width="{w*.2}" height="{h}" fill="#edf3f4"/>')
            for p in range(0, 101, 25):
                yp = y+h-p*h/100
                line(x, yp, x+w, yp, "#a6b9c2" if not p else "#dce5e9")
                text(x-10, yp+5, f"{p}%", 16, anchor="end")
            for k in range(6):
                xp = x+w*k/5
                text(xp, y+h+23, f"{k*.5:g}", 16, anchor="middle")
            for m in models:
                series = group[m, bars, shake]
                pts = []
                for r in series:
                    v = pct(r, series, equal)
                    if r["frame"] < 0 or v is None:
                        continue
                    assert -.001 <= v <= 100.001
                    pts.append(f'{x+r["frame"]*w/150:.2f},{y+h-v*h/100:.2f}')
                if pts:
                    svg.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{colors[m]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    text(34, 730, "Time in seconds", 18, bold=True)
    text(262, 730, "Shading marks the return to centre and settling after 2 s of drive.", 17)
    svg.append("</g></svg>")
    xml = "\n".join(svg)+"\n"
    ET.fromstring(xml)
    return xml


def plate_chart():
    """Independent models use different definitions of loss. Keep separate axes."""
    with (HERE/"Reference/retained.csv").open(newline="", encoding="utf-8") as fp:
        rows = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(fp)]
    assert len(rows) == 6*2*4*2*11
    xml = ['<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="444" viewBox="0 0 1060 444" role="img" aria-labelledby="title desc">',
           '<title id="title">Independent plate assay</title><desc id="desc">Six-seed means at friction 0.38. Retention uses the initial poured mass. Panels have different vertical scales.</desc>',
           '<rect width="1060" height="444" fill="white"/>',
           '<g font-family="Arial, Helvetica, sans-serif" fill="#123044">']
    def text(x, y, label, size=17, anchor="start", weight=400):
        xml.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{escape(label)}</text>')
    text(34, 43, "Small plate experiment", 29, weight=700)
    text(34, 75, "Poured mass remaining after settling · six-seed means · friction 0.38", 19)
    for s, label in enumerate(("Hold", "Shake")):
        x = 736 + 147*s
        color = ("#3369ad", "#007565")[s]
        xml.append(f'<path d="M{x},36h38" stroke="{color}" stroke-width="4"/>')
        text(x+48, 43, label, 19, weight=700)
    for j, bars in enumerate((12, 21)):
        lo, hi = (0, 30) if j == 0 else (50, 90)
        x, y, w, h = 78+514*j, 143, 426, 206
        text(x, y-17, f"{bars} slats", 20, weight=700)
        xml.append(f'<rect x="{x+.8*w}" y="{y}" width="{w*.2}" height="{h}" fill="#edf3f4"/>')
        for t in range(lo, hi+1, 10):
            yp = y+h*(hi-t)/(hi-lo)
            xml.append(f'<path d="M{x},{yp}h{w}" stroke="#dce5e9"/>')
            text(x-10, yp+5, f"{t}%", 16, "end")
        for k in range(6):
            text(x+w*k/5, y+h+24, f"{k*.5:g}", 16, "middle")
        for s in (0, 1):
            pts = []
            for f in range(0, 151, 15):
                subset = [r for r in rows if (r["bars"],r["shake"],r["frame"],r["mu"],r["substeps"]) == (bars,s,f,.38,224)]
                assert len({r["seed"] for r in subset}) == 6
                v = 100*statistics.mean(r["retained_g"]/r["loaded_g"] for r in subset)
                assert lo <= v <= hi
                pts.append((x+f*w/150, y+h*(hi-v)/(hi-lo)))
            color = ("#3369ad", "#007565")[s]
            points = " ".join(f"{a:.2f},{b:.2f}" for a,b in pts)
            xml.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
            for a, b in pts:
                xml.append(f'<circle fill="{color}" cx="{a:.2f}" cy="{b:.2f}" r="3.5"/>')
    text(34, 418, "Time in seconds", 18, weight=700)
    text(262, 418, "Vertical scales differ. Shading marks the return and settling interval.", 17)
    xml.append("</g></svg>")
    svg = "\n".join(xml)+"\n"
    ET.fromstring(svg)
    return svg


def timing(series):
    values = [r["gpu_ms"] for r in series if 1 <= r["frame"] <= 120]
    return statistics.mean(values), sorted(values)[113]


def produce(review, equal, models, equal_models, prior):
    out = ["# Shaking and drainage", ""]
    if prior:
        out += ["**Preliminary run with earlier DLLs only.**", ""]
    out += [
        "The production dig measures pickup and drainage together. The equal-load test removes the pickup difference. Both advance all 1,850,398 grains. Each table reports one run per condition. The recorded GPU was an RTX 5070 Ti.", "",
        "Each trial compares a stationary pose with 2 s of lateral motion followed by a 0.5 s return and settling interval. The horizontal targets are 9 sin(33t) and 4 sin(24t) mm at 60 Hz with a 0.29 m/s speed cap. Pitch stays at −0.09 radians and yaw at −0.15. The clear openings are 5.385 mm at 12 slats and 1.955 mm at 21.", "",
        "## After excavation", "",
        "[Review.cpp](Review.cpp) follows 101 frames of the [same stroke](../Check/Trial.cpp) before frame zero. It then tracks the IDs initially inside the basket. The basket measurement counts centres above 75 mm in world space and inside a local 106 × 50 × 128 mm prism above the slats. A grain may leave and return. Entry by other IDs affects total basket mass but cannot increase the tracked cohort. Independent pickups can differ across hold and shake even for the same DLL.", "",
        "![After excavation, retention during hold and shake at each slat count](Review.svg)", "",
        "All gram values below are total basket mass. Percentages use the original IDs in each run. Columns marked H and S refer to hold and shake.", "",
        "| Slats | Solver | Start H (g) | Start S (g) | End H (g) | End S (g) | Retained H | Retained S |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bars in [12, 21]:
        for m in models:
            a, b = [review[m, bars, s] for s in (0, 1)]
            out.append(f"| {bars} | {names[m]} | {a[0]['mass_g']:.2f} | {b[0]['mass_g']:.2f} | {a[-1]['mass_g']:.2f} | {b[-1]['mass_g']:.2f} | {pct_label(pct(a[-1],a,False))} | {pct_label(pct(b[-1],b,False))} |")
    out += ["", "## Equal starting load", "",
        "[Equal.cpp](Equal.cpp) places the same 10,316 IDs weighing 44.9695 g in each basket. Frame −1 is the untouched load. Frame zero follows a 2.5 mm vertical lift. Percentages below and on the chart use frame −1 as denominator. The chart starts at frame zero so the first drop includes the response to that lift. [Protocol and diagnostics](Equal.md).", "",
        "![Equal load, retention during hold and shake at each slat count](Equal.svg)", "",
        "| Slats | Solver | End H (g) | End S (g) | Retained H | Retained S | H minus S (pp) |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bars in (12, 21):
        for m in equal_models:
            a, b = [equal[m, bars, s][-1] for s in (0, 1)]
            out.append(f"| {bars} | {names[m]} | {a['mass_g']:.3f} | {b['mass_g']:.3f} | {a['held_fraction']*100:.2f}% | {b['held_fraction']*100:.2f}% | {(a['held_fraction']-b['held_fraction'])*100:.2f} |")
    out += ["", "## GPU time and contact diagnostics", "",
        "D3D11 timestamps bracket the solver dispatch for each simulated 1/60 s frame after excavation. The mean and nearest-rank 95th percentile use frames 1–120 of each shake run. Readback, CPU analysis and drawing are outside this interval. Times include all solver passes, so these figures cannot isolate neural inference or predict rendered frame rate.", "",
        "Bar diagnostics count centres inside the 3 mm thick slats away from ribs. Peak counts are simultaneous and affected-frame counts include frames 0–150. A zero count cannot exclude partial overlap or between-frame penetration.", "",
        "| Slats | Solver | Mean (ms) | P95 (ms) | Peak inside, H | Peak inside, S | Frames affected, S |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bars in (12, 21):
        for m in models:
            a, b = [review[m, bars, s] for s in (0, 1)]
            mean, high = timing(b)
            out.append(f"| {bars} | {names[m]} | {mean:.2f} | {high:.2f} | {max(r['slat_centres'] for r in a):.0f} | {max(r['slat_centres'] for r in b):.0f} | {sum(r['slat_centres'] > 0 for r in b)} |")
    out += ["", "Equal-load diagnostics use only the seeded cohort for bar and isolation tests. Each pair below reports hold then shake. A crossing flags a frame segment interpolated through a bar. Persistent isolation requires five consecutive observations of less than 1 µm movement while clear of nearby grains and modelled surfaces. Tray violations use the entire bed.", "",
        "| Slats | Solver | Peak inside H / S | Crossing flags H / S | Peak persistent isolation H / S | Peak tray violations H / S |",
        "| ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for bars in (12, 21):
        for m in equal_models:
            def pair(key, op=max):
                return " / ".join(f"{op(r[key] for r in equal[m,bars,s]):.0f}" for s in (0,1))
            out.append(f"| {bars} | {names[m]} | {pair('slat_centres')} | {pair('crossings',sum)} | {pair('isolated_still_5')} | {pair('tray_leaks')} |")
    out += ["", "## Interpretation", ""]
    if not prior:
        for n in (12, 21):
            current, old = review["EXAMM9",n,1], review["EXAMM8",n,1]
            t = timing(current)[0]
            trace = timing(review["TRACE",n,1])[0]
            eq = equal["EXAMM9",n,1][-1]["held_fraction"]
            delta = 100*(eq - equal["TRACE",n,1][-1]["held_fraction"])
            out += [f"- With {n} slats, EXAMM - 9 picked up {current[0]['mass_g']:.2f} g before shaking compared with {old[0]['mass_g']:.2f} g for EXAMM - 8. On the equal load its final retained share differed from TRACE by {delta:+.2f} percentage points. The GPU time reduction relative to TRACE was {100*(1-t/trace):.1f}% on the post-dig shake."]
        out.append("")
    out += [
        "Less retained mass can reflect sifting, lateral spillage, motion through solid bars or failure to lift grains. A large retained share can reflect jamming or stalled motion. Neither endpoint ranks physical accuracy. The local TRACE implementation is a runtime comparator. These timings do not measure the published paper’s implementation.", "",
        "In a separate [small CPU test](Reference/README.md), the 12-bar plate drained completely at nominal friction. With 21 bars, 55.08% remained after holding and 53.43% after shaking. The 29 oversize spheres alone accounted for 53.43% of that stratified sample. This ideal plate has retaining walls and no central rib. Its loss criterion is full clearance below the plate, unlike leaving a basket prism. It supplies a sensitivity check only. The [training corpus](../Data/README.md) covers the 21-bar gap but has narrower openings than the 12-bar case. Neither the complete scoop nor repeated shaking appears in those training cases.", "",
        "![Independent small plate study with different vertical scales for each opening](Reference/Plate.svg)", "",
        "## Reproduce", "",
        "Build the scene DLLs first. From the project root, use a fresh output directory for the excavation logs and follow [Equal.md](Equal.md) for the matching load logs.", "",
        "```powershell",
        "$src = 'Approaches/12-EXAMM-9/Shake'",
        "$assets = 'Assets/StreamingAssets/Approaches'",
        "$work = 'Checks/Examm9'",
        "New-Item -ItemType Directory -Force $work | Out-Null",
        "clang++.exe -std=c++20 -O3 -static -municode '-Wl,--threads=1' \"$src/Review.cpp\" -ld3d11 -o \"$work/Review.exe\"",
        "& \"$work/Review.exe\" $assets \"$work/prior.csv\" prior",
        "& \"$work/Review.exe\" $assets \"$work/new.csv\" new", "```", "",
        "The archived [dig frames](Review.csv) and [equal-load frames](Equal.csv) preserve the raw columns. Run `python Report.py --archived` from this folder to redraw the charts and tables. To merge new runs, pass the directory containing prior.csv, new.csv, Equal/Prior/equal.csv and Equal/New/equal.csv instead. The report generator uses Python 3.10+ and its standard library.", ""]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path)
    parser.add_argument("--prior", action="store_true", help="Preview older solvers only")
    parser.add_argument("--archived", action="store_true", help="Use archived frame logs")
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    if args.archived:
        review, equal = [HERE/"Review.csv"], [HERE/"Equal.csv"]
        with review[0].open(newline="", encoding="utf-8") as fp:
            args.prior = all(row["model"] != "EXAMM9" for row in csv.DictReader(fp))
    elif args.root:
        review, equal = [args.root/"prior.csv"], [args.root/"Equal/Prior/equal.csv"]
        if not args.prior:
            review.append(args.root/"new.csv")
            equal.append(args.root/"Equal/New/equal.csv")
            prior_ids, new_ids = [p.parent/"ids.csv" for p in equal]
            if prior_ids.exists() and new_ids.exists():
                assert prior_ids.read_bytes() == new_ids.read_bytes(), "Equal-load seed mismatch"
    else:
        parser.error("Specify the run root or --archived")
    models = list(names)[:-1] if args.prior else list(names)
    equal_models = [m for m in models if m != "EXAMM8"]
    rows, r = frames(review, models)
    identical, e = frames(equal, equal_models, equal=True)
    charts = [chart(models, r, False), chart(equal_models, e, True)]
    plate = plate_chart()
    report = produce(r, e, models, equal_models, args.prior)
    args.out.mkdir(parents=True, exist_ok=True)
    for prefix, payload, svg in zip(("Review", "Equal"), (rows, identical), charts):
        if not args.archived or args.out.resolve() != HERE:
            archive(args.out / (prefix+".csv"), payload)
        (args.out / (prefix+".svg")).write_text(svg, encoding="utf-8", newline="\n")
    (args.out/"README.md").write_text(report, encoding="utf-8", newline="\n")
    (args.out/"Reference").mkdir(exist_ok=True)
    (args.out/"Reference/Plate.svg").write_text(plate, encoding="utf-8", newline="\n")
    print(f"Checked {len(rows)} excavation frames and {len(identical)} equal-load frames")


if __name__ == "__main__":
    main()
