"""Compare complete test splits to the single-run TRACE v2 appendix tables."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import fmean, median

from records import SPLITS, check_sizes

PAPER = json.loads(Path(__file__).with_name("published.json").read_text(encoding="utf8"))


def rollout_target(measured, published):
    # Appendix means are rounded to 0.01 x 10^-2. Be conservative if
    # the last printed digit can change a 30 percent conclusion.
    lo, hi = (published - 0.00005) * 0.70, (published + 0.00005) * 0.70
    status = "met" if measured <= lo else "missed" if measured > hi else "rounding_sensitive"
    return dict(threshold_from_printed_mean=round(0.70 * published, 6),
                status=status)


def comparison(directory):
    meta = json.loads((directory / "summary.json").read_text(encoding="utf8"))
    with (directory / "trajectories.csv").open(newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    dim = meta["dimension"]
    spec = SPLITS[dim]
    if (meta["dataset"] != spec.name or meta["split"] != "test"
            or not meta["full_split"] or meta["test_sha256"] != spec.sha256
            or len(rows) != spec.scenes or meta["trajectories"] != spec.scenes
            or meta["dt_seconds"] != 0.0025
            or [int(r["trajectory"]) for r in rows] != list(range(1, spec.scenes + 1))):
        raise ValueError(f"Need a complete, ordered test split in {directory}")
    check_sizes(dim, [int(r["particles"]) for r in rows])
    if meta["protocol"] == "15 x 20 reset" and dim == 2:
        fields = ["short_avg"]
    elif meta["protocol"] == "300 autoregressive":
        fields = ["roll_avg", "final", "deposit" if dim == 2 else "ke_peak_ratio"]
    else:
        raise ValueError("Unknown task protocol")

    table = PAPER[spec.name]
    values = {}
    for name in fields:
        data = [float(r[name]) for r in rows]
        if any(not math.isfinite(v) or v < 0 for v in data):
            raise ValueError(f"Invalid {name} in {directory}")
        stat, value = ("median", median(data)) if name == "ke_peak_ratio" else ("mean", fmean(data))
        if not math.isclose(value, meta["stats"][name][stat], abs_tol=1e-12, rel_tol=1e-12):
            raise ValueError(f"{name} differs between CSV and summary")
        ref = table[stat][name]
        item = dict(statistic=stat, measured=value, published=ref)
        if name == "ke_peak_ratio":
            item["ideal"] = 1.0
        else:
            item["error_reduction_pct"] = 100 * (1 - value / ref)
        if name == "roll_avg":
            item["goal_30pct_lower_rollout_rmse"] = rollout_target(value, ref)
        values[name] = item
    return dict(dataset=spec.name, protocol=meta["protocol"], trajectories=len(rows),
                exe=meta["exe"], exe_sha256=meta["exe_sha256"], test_sha256=spec.sha256,
                published_table=table["appendix"], metrics=values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+", help="Directories from evaluate.py")
    parser.add_argument("--out", type=Path, help="Optional new JSON file")
    args = parser.parse_args()
    report = dict(source=PAPER["source"],
                  scope="Rounded published TRACE values. Negative reduction means larger error. "
                        "The 30 percent target applies to mean rollout RMSE in each dimension. "
                        "Timing is excluded.",
                  comparisons=[comparison(path) for path in args.runs])
    result = json.dumps(report, indent=2, allow_nan=False)
    if args.out:
        with args.out.open("x", encoding="utf8") as f:
            f.write(result + "\n")
    print(result)


if __name__ == "__main__":
    main()
