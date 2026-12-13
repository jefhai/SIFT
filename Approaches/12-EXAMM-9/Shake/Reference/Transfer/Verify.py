"""Check the time ordering of the archived contact paths and summarize paired motion."""
import csv
import math
import statistics as st
from pathlib import Path
from xml.etree import ElementTree

root = Path(__file__).resolve().parent
with (root / "events.csv").open(encoding="utf-8", newline="") as fp:
    rows = list(csv.DictReader(fp))
seeds = sorted({int(r["seed"]) for r in rows})
assert len(seeds) == 6
records = {}
for r in rows:
    key = int(r["seed"]), int(r["substeps"]), int(r["id"])
    assert key not in records and all(math.isfinite(float(v)) for k, v in r.items() if k != "group")
    records[key] = r
assert len(records) == 6*2*144

for seed in seeds:
    for sub in (224, 448):
        for i in range(144):
            r = records[seed, sub, i]
            for field in ("x_mm", "y_mm", "z_mm", "r_mm"):
                assert r[field] == records[seed, 224, i][field]
            assert abs(2*float(r["odd4_mm"])-float(r["plus_vs_hold_mm"])-float(r["hold_vs_minus_mm"])) < 1e-8
            touched = any(int(r["touched_"+arm]) for arm in ("plus", "minus", "hold"))
            reached = False
            for arm in ("plus", "minus"):
                tick = int(r[arm+"_tick"])
                parent = int(r[arm+"_from"])
                hops = int(r[arm+"_hops"])
                force = float(r[arm+"_delta_N"])
                if tick < 0:
                    assert (tick, parent, hops, force) == (-1, -2, -1, 0)
                    continue
                reached = True
                assert 0 <= tick < 4*sub and force >= 1e-12
                if hops == 0:
                    assert parent == -1 and (int(r["touched_"+arm]) or int(r["touched_hold"]))
                else:
                    sender = records[seed, sub, parent]
                    assert 0 <= int(sender[arm+"_tick"]) < tick
                    assert int(sender[arm+"_hops"])+1 == hops
            assert r["group"] == ("direct" if touched else "relayed" if reached else "unreached")
            if not int(r["off_direct"]):
                assert float(r["off_odd4_mm"]) == 0


def series(sub, group):
    return [r for r in rows if int(r["substeps"]) == sub and r["group"] == group]


def trajectory(q):
    return [0.] + [st.mean(float(r[f"odd{k}_mm"]) for r in q) for k in range(1, 5)]


def summary(q, sub, group, seed):
    end = [float(r["odd4_mm"]) for r in q]
    clean = [r for r in q if not int(r["off_direct"])]
    return [sub, group, seed, len(q), *trajectory(q)[1:], st.median(end), len(clean),
            st.mean(float(r["odd4_mm"]) for r in clean) if clean else "",
            st.mean(float(r["off_odd4_mm"]) for r in clean) if clean else ""]


with (root/"summary.csv").open("w", newline="", encoding="utf-8") as fp:
    writer = csv.writer(fp, lineterminator="\n")
    writer.writerow(["substeps", "group", "seed", "ids", "mean1_mm", "mean2_mm", "mean3_mm", "mean4_mm",
                     "median4_mm", "also_clear_off", "matched_on4_mm", "matched_off4_mm"])
    for sub in (224, 448):
        for group in ("direct", "relayed", "unreached"):
            q = series(sub, group)
            for seed in seeds:
                writer.writerow(summary([r for r in q if int(r["seed"]) == seed], sub, group, seed))
            result = summary(q, sub, group, "all")
            writer.writerow(result)
            print(*result)

svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="494" viewBox="0 0 1040 494" role="img" aria-labelledby="title desc">',
       '<title id="title">Response to a mirrored divider pulse</title>',
       '<desc id="desc">Measured CPU contact paths. Mean horizontal half-difference in millimetres over four steps. The paired control includes only grains clear of the divider in both experiments.</desc>',
       '<rect width="1040" height="494" fill="#fff"/>',
       '<g font-family="Arial, Helvetica, sans-serif">']


def text(x, y, label, size=18, color="#123044", bold=False, align="start"):
    svg.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{align}">{label}</text>')


text(30, 41, "Motion through a contact chain", 30, bold=True)
text(30, 74, "CPU experiment   /   Six independent piles   /   Mean horizontal half-difference in mm", 19)
for k in range(6):
    y = 399-55*k
    svg.append(f'<path d="M65,{y}h438" stroke="#d1e0e4"/>')
    text(49, y+6, k, 17, align="end")
for k in range(5):
    text(65+109.5*k, 428, k, 17, align="middle")
text(284, 464, "Pulse step at 120 Hz", 18, align="middle")
for group, label, color in (("direct", "Direct", "#bd530f"), ("relayed", "Relayed", "#007565"),
                            ("unreached", "Unreached", "#597082")):
    q = series(224, group)
    y = [399 - 55*v for v in trajectory(q)]
    points = " ".join(f"{65+k*109.5},{a}" for k, a in enumerate(y))
    svg.append(f'<polyline points="{points}" stroke="{color}" stroke-width="4" fill="none"/>')
    for k, a in enumerate(y):
        svg.append(f'<circle cx="{65+k*109.5}" cy="{a}" r="4.5" fill="{color}"/>')
    text(518, y[-1]+6, f"{label}  {len(q)}", 17, color, bold=True)
matched = [r for r in series(224, "relayed") if not int(r["off_direct"])]
svg.append('<rect x="698" y="124" width="313" height="276" rx="10" fill="#edf5f4"/>')
text(720, 159, f"{len(matched)} matched grains", 22, bold=True)
text(720, 192, "No direct divider force", 17)
text(720, 215, "in either experiment", 17)
for k, field in enumerate(("odd4_mm", "off_odd4_mm")):
    y = 266+55*k
    text(720, y, ("Pairs on", "Pairs off")[k], 18)
    text(984, y, f"{st.mean(float(r[field]) for r in matched):.3f} mm", 22, "#007565", True, "end")
text(720, 375, "Mean response at step 4", 17)
svg.append("</g></svg>")
chart = "\n".join(svg)+"\n"
ElementTree.fromstring(chart)
(root/"Relay.svg").write_text(chart, encoding="utf-8", newline="\n")
