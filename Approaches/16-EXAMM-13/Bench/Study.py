"""Aggregate retained lift profiles and optional, separate full-bed screens."""
import argparse
import csv
import math
from pathlib import Path

PILOTS = """
Width08 Width12 Core08 Fixed Learn Mix J1 S1 R1 J2 S2 R2
AnchorTrial CenterTrial BlendTrial CarryTrial EvolvedTrial DenseTrial D12Trial
SharedTrial SurfaceTrial AdaptTrial LocalTrial BroadTrial PooledTrial MiddleTrial
""".split()
SNAPSHOTS = {"F001", "F017", "F042", "F074", "F101", "F124", "F184"}


def read(path):
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def measure(rows, ms, flags):
    frames = [r for r in rows if math.isclose(float(r["ms"]), ms, abs_tol=1e-6)]
    if len(frames) != 1:
        flags.append(f"{'missing' if not frames else 'duplicate'}_{round(ms)}ms")
        return (None,) * 3
    mass, deep, height = (float(frames[0][k]) for k in ("aligned_g", "deep10_g", "p95_mm"))
    if not (0 <= deep <= mass and 0 < mass < math.inf and 0 <= height < math.inf):
        flags.append(f"invalid_{round(ms)}ms")
        return (None,) * 3
    return mass, 100 * deep / mass, height


def screen(data, flags):
    if not data:
        return None, None
    if (len(data) != len(SNAPSHOTS) or {r["snapshot"] for r in data} != SNAPSHOTS
            or any(r["model"] != "EXAMM13" or int(r["grains"]) != 1850398 for r in data)):
        flags.append("invalid_screen")
        return None, None
    leaks = max(int(r["leaks"]) for r in data)
    top = max(float(r["top_y_mm"]) for r in data)
    if leaks:
        flags.append("screen_leaks")
    if top > 500:
        flags.append("screen_above_500mm")
    return leaks, top


def summarize(root, audit):
    for name in ["TRACE", "EXAMM12", *PILOTS]:
        baseline = name not in PILOTS
        solver = name if baseline else "EXAMM13"
        data = read(audit if baseline else root / name / "profile.csv")
        checks = [] if baseline else read(root / name / "Screen" / "quality.csv")
        for slats in (12, 21):
            flags = []
            tag = f"{solver}-{slats}-auto-0-1-8"
            rows = [r for r in data if r["tag"] == tag]
            if len(rows) != 43:
                flags.append("incomplete_profile")
            result = dict(candidate=name, slats=slats)
            for label, ms in [("stop", 0), ("plus33", 100 / 3), ("plus400", 400)]:
                values = measure(rows, ms, flags)
                for field, value in zip(("g", "deep10_pct", "p95_mm"), values):
                    result[f"{label}_{field}"] = value
            for key in ("g", "p95_mm"):
                start, end = result["stop_" + key], result["plus33_" + key]
                result["change33_" + key] = None if None in (start, end) else end - start
            result["screen_max_leaks"], result["screen_max_top_mm"] = screen(checks, flags)
            result["flags"] = "|".join(flags)
            yield {k: f"{v:.6f}" if isinstance(v, float) else v for k, v in result.items()}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidates", type=Path)
    p.add_argument("baseline_contacts", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    rows = list(summarize(args.candidates, args.baseline_contacts))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
