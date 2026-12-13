"""Run a frozen binary on the official held-out TRACE Sand tasks."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from time import perf_counter

import numpy as np

from metrics import metrics, rmse, short_metrics
from records import SPLITS, check_sizes, index_test, read_scene, sha256


def predict(exe, workdir, seed, steps):
    count, dim = seed.shape[1:]
    src, dst = workdir / "seed.bin", workdir / "pred.bin"
    dst.unlink(missing_ok=True)
    with src.open("wb") as f:
        f.write(struct.pack("<II", count, dim))
        seed.astype("<f4", copy=False).tofile(f)
    start = perf_counter()
    proc = subprocess.run([str(exe), str(src), str(dst), str(steps)], capture_output=True)
    wall = perf_counter() - start
    if proc.returncode:
        log = (proc.stdout + proc.stderr).decode("utf8", errors="replace")
        raise RuntimeError(f"{exe} exited {proc.returncode}\n{log[-2048:]}")
    if not dst.is_file() or dst.stat().st_size != (steps + 1) * count * dim * 4:
        raise ValueError("Missing output or wrong prediction length")
    pred = np.fromfile(dst, dtype="<f4").reshape(steps + 1, count, dim)
    return pred, wall


def score_scene(x, run, short):
    curves = {}
    if short:
        windows = []
        wall = 0.0
        for start in range(0, 300, 20):
            pred, seconds = run(x[start:start + 2], 20)
            wall += seconds
            windows.append(rmse(pred, x[start + 1:start + 22]))
        result = short_metrics(np.stack(windows), curves)
    else:
        pred, wall = run(x[:2], 300)
        result = metrics(pred, x[1:302], curves)
    return dict(particles=int(x.shape[1]), **result, process_wall_s=wall), curves


def stats(items):
    a = np.asarray(items, dtype=float)
    q25, median, q75 = np.percentile(a, [25, 50, 75])
    return dict(mean=float(a.mean()), std_population=float(a.std()),
                median=float(median), q25=float(q25), q75=float(q75))


def write_curves(path, runs, short):
    columns = {"step": range(1, 301), "t_seconds": np.arange(1, 301) * 0.0025}
    if short:
        columns["step_in_window"] = 1 + np.arange(300) % 20
    for name in runs[0]:
        a = np.stack([r[name] for r in runs]).astype(float)
        columns[name + "_mean"] = a.mean(axis=0)
        for p, q in zip(("q25", "median", "q75"), np.percentile(a, [25, 50, 75], axis=0)):
            columns[name + "_" + p] = q
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values()))


def evaluate(args):
    spec = SPLITS[args.dim]
    exe = args.exe.resolve(strict=True)
    binary_digest = sha256(exe)
    path, offsets = index_test(args.data, args.dim)
    offsets = offsets[:args.limit]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    print(f"{spec.name}  {len(offsets)} trajectories  {args.workers} workers", flush=True)

    def run(i):
        try:
            x = read_scene(path, offsets[i], args.dim)
            with tempfile.TemporaryDirectory(dir=out) as temp:
                def simulate(seed, horizon):
                    return predict(exe, Path(temp), seed, horizon)
                result, curves = score_scene(x, simulate, args.short)
            return dict(trajectory=i + 1, **result), curves
        except Exception as exc:
            raise RuntimeError(f"Trajectory {i + 1} failed") from exc

    rows, curves = [], []
    start = perf_counter()
    with (out / "trajectories.csv").open("w", newline="", encoding="utf8") as f:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for row, series in pool.map(run, range(len(offsets))):
                if not rows:
                    writer = csv.DictWriter(f, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
                rows.append(row)
                curves.append(series)
                print(f"{len(rows)}/{len(offsets)}  N={row['particles']}  "
                      f"process {row['process_wall_s']:.3f}s", flush=True)
    elapsed = perf_counter() - start
    if sha256(exe) != binary_digest:
        raise RuntimeError("Executable changed during the test")
    full = len(rows) == spec.scenes
    if full:
        check_sizes(args.dim, [row["particles"] for row in rows])
    write_curves(out / "curves.csv", curves, args.short)
    summary = dict(
        dataset=spec.name, test_sha256=spec.sha256, exe=exe.name, exe_sha256=binary_digest,
        dimension=args.dim, split="test", trajectories=len(rows), full_split=full,
        particle_total=sum(row["particles"] for row in rows),
        protocol="15 x 20 reset" if args.short else "300 autoregressive", dt_seconds=0.0025,
        workers=args.workers, batch_wall_s=elapsed,
        timing_scope="Local process wall time includes process startup and file I/O. "
                     "Concurrent workers may overlap. No GPU throughput comparison.",
        stats={key: stats([row[key] for row in rows]) for key in rows[0]
               if key != "trajectory"})
    report = json.dumps(summary, indent=2, allow_nan=False)
    (out / "summary.json").write_text(report + "\n", encoding="utf8")
    print(report)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True, help="Directory of .tfrecord and .json files")
    p.add_argument("--dim", type=int, choices=[2, 3], required=True)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True, help="New output directory")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--limit", type=int, help="First N scenes only for a pilot")
    p.add_argument("--short", action="store_true", help="2D reset protocol")
    args = p.parse_args()
    if args.workers < 1:
        p.error("Choose at least one worker")
    if args.limit is not None and not 1 <= args.limit <= SPLITS[args.dim].scenes:
        p.error("Limit is out of range")
    if args.short and args.dim != 2:
        p.error("The published short benchmark is 2D only")
    evaluate(args)


if __name__ == "__main__":
    main()
