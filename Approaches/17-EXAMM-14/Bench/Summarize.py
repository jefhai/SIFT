"""Validate the 184-frame litter study and print its principal measurements."""
from pathlib import Path
import argparse
import csv
import math
from statistics import fmean, pstdev


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source, strict=True))


def check(ok, why):
    if not ok:
        raise ValueError(why)


def main(root):
    measured = root / "Timing"
    data = read(measured / "frames.csv")
    host = read(measured / "host.csv")
    trials = read(measured / "summary.csv")
    quality = read(measured / "quality.csv")
    names = ["EXAMM13", "EXAMM14"]
    order = names + names[::-1] + names[::-1]
    check([r["model"] for r in trials] == order, "Unexpected trial order")
    check(len(data) == len(host) == 184*6 and len(quality) == 26, "Missing observations")
    for i, trial in enumerate(trials):
        tag = (trial["model"], str(i//2+1))
        check(trial["repeat"] == tag[1] and int(trial["slot"]) == i%2+1, "Bad repeat")
        check(int(trial["frames"]) == 184 and int(trial["grains"]) == 1850398, "Bad population")
        check(abs(float(trial["mass_kg"])-8.35780687692) < 1.e-7, "Bad mass")
        times = []
        for f in range(1, 185):
            row = data[184*i+f-1]
            clock = host[184*i+f-1]
            for record in (row, clock):
                check((record["model"], record["repeat"]) == tag and int(record["frame"]) == f,
                      "Missing or shuffled frame")
            check(int(row["samples_400hz"]) == 40*f//6, "400 Hz phase mismatch")
            observed = float(row["gpu_ms"])
            ticks = int(clock["end_tick"])-int(clock["start_tick"])
            check(observed > 0 and math.isclose(observed, 1000*ticks/int(clock["frequency_hz"]),
                                                rel_tol=1e-9), "GPU timestamp mismatch")
            times.append(observed)
        check(math.isclose(fmean(times), float(trial["mean_gpu_ms"]), rel_tol=1e-9), "Bad mean")
        check(math.isclose(sorted(times)[174], float(trial["p95_gpu_ms"]), rel_tol=1e-9), "Bad p95")
        snapshots = [r for r in quality if (r["model"], r["repeat"]) == tag]
        expected = [74, 101, 184] if i >= 2 else [1, 17, 42, 74, 101, 124, 184]
        check([int(r["snapshot"][1:]) for r in snapshots] == expected, "Missing readback")

    elapsed = {}
    for name in names:
        times = [float(r["mean_gpu_ms"]) for r in trials if r["model"] == name]
        elapsed[name] = fmean(times)
        reads = [r for r in quality if r["model"] == name]
        lift = [r for r in reads if r["snapshot"] == "F101"]
        print(name, "GPU mean, population SD (ms)", fmean(times), pstdev(times))
        print("F101 lift g", fmean(float(r["lift_g"]) for r in lift),
              "overlapping pairs", fmean(int(r["overlapping_pairs"]) for r in lift))
        print("Max sampled severe pairs", max(int(r["over_50pct"]) for r in reads),
              "max sampled leaks", max(int(r["leaks"]) for r in reads))
    print("Change in GPU time (%)", 100*(elapsed[names[1]]/elapsed[names[0]]-1))

    moving = {}
    cases = read(root / "Equal" / "cases.csv")
    for name in ["TRACE"] + names:
        rows = [r for r in cases if r["solver"] == name]
        check(sorted((int(r["width"]), int(r["speed_mm_s"])) for r in rows)
              == [(w, s) for w in (8, 16) for s in (0, 130, 260)], "Bad fixture")
        moving[name] = fmean(float(r["rmse_mm"]) for r in rows if int(r["speed_mm_s"]))
        print(name, "equal-load moving RMSE (mm)", moving[name])
    print("RMSE reduction from EXAMM13 (%)", 100*(1-moving[names[1]]/moving[names[0]]))
    print("Target for 30% reduction from local TRACE (mm)", moving["TRACE"]*.7)
    profiles = read(root / "Automatic.csv") + read(root / "Level.csv")
    for slots in (12, 17, 21):
        for name in names:
            key = f"{name}-{slots}-"
            rows = [r for r in profiles if r["tag"].startswith(key)]
            times = [float(r["ms"]) for r in rows]
            check(len(set(times)) == len(rows) and times == sorted(times), "Duplicate or shuffled lift")
            print(key, "mass g at stop, +100 and +400 ms",
                  [round(float(rows[times.index(t)]["aligned_g"]), 3) for t in (0, 100, 400)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    main(parser.parse_args().results)
