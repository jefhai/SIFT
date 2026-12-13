"""Score the D3D hardware Sand backend sequentially on the TRACE test split."""
import argparse
import csv
import json
import math
from pathlib import Path
import tempfile
from time import perf_counter

import numpy as np

from neighbours import edges
from evaluate import predict, score_scene, stats, write_curves
from records import SPLITS, check_sizes, index_test, read_scene, sha256


def shader_hashes(exe, dim):
    files = {p.name: sha256(p) for p in sorted(exe.parent.glob("*.cso")) if p.is_file()}
    for stage in ("Grid", "Points"):
        name = f"{stage}{dim}.cso"
        if name.casefold() not in {n.casefold() for n in files}:
            raise FileNotFoundError(exe.parent / name)
    return files


def read_timestamp(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if len(lines) < 2 or not lines[1].strip():
        raise ValueError("GPU timestamp sidecar must include the adapter name")
    ms = float(lines[0])
    if not math.isfinite(ms) or ms <= 0:
        raise ValueError("Expected a positive finite GPU timestamp span in ms")
    return ms, lines[1].strip()


def gpu_scene(exe, folder, x, short):
    sidecar = folder / "pred.bin.gpu.txt"
    spans, adapters = [], set()
    counts = {}

    def run(seed, horizon):
        # A missing window measurement must never inherit a previous timestamp.
        sidecar.unlink(missing_ok=True)
        prediction, seconds = predict(exe, folder, seed, horizon)
        ms, adapter = read_timestamp(sidecar)
        spans.append(ms)
        adapters.add(adapter)
        if horizon == 300 and x.shape[2] == 3:
            for frame in [0,75,150,225,300]:
                counts[f"edges_pred_{frame}"]=edges(prediction[frame])
                counts[f"edges_ref_{frame}"]=edges(x[frame+1])
            counts['final_edges_ratio']=counts['edges_pred_300']/counts['edges_ref_300']
        return prediction, seconds

    result, curves = score_scene(x, run, short)
    if len(adapters) != 1 or len(spans) != (15 if short else 1):
        raise RuntimeError("Inconsistent adapter or GPU query count")
    result.update(counts)
    ms = math.fsum(spans)
    result.update(gpu_total_ms=ms, gpu_ms_per_step=ms / 300)
    return result, curves, adapters.pop()


def timing(rows):
    """Fit time against particle count over scenes, including a fixed overhead."""
    times = np.array([r["gpu_ms_per_step"] for r in rows])
    n = np.array([r["particles"] for r in rows], dtype=float)
    total = math.fsum(r["gpu_total_ms"] for r in rows)
    scaling = None
    if len(rows) >= 3 and np.ptp(n) > 0:
        x = (n - n.mean()) / 1000
        y = times - times.mean()
        slope = float(x @ y / (x @ x))
        residual = y - slope * x
        scaling = dict(
            sample_count=len(rows), min_particles=int(n.min()), max_particles=int(n.max()),
            slope_ms_per_step_per_1000_particles=slope,
            intercept_ms_per_step=float(times.mean() - slope * n.mean() / 1000),
            r_squared=float(1 - residual @ residual / (y @ y)) if y @ y > 0 else None)
    return dict(total_ms=total, total_steps=len(rows) * 300,
                mean_ms_per_step=total / (len(rows) * 300),
                p95_scene_ms_per_step=float(np.percentile(times, 95)),
                particle_steps_per_second=float(300000 * n.sum() / total),
                scaling=scaling)


def evaluate(args):
    exe = args.exe.resolve(strict=True)
    exe_hash = sha256(exe)
    shaders = shader_hashes(exe, args.dim)
    spec = SPLITS[args.dim]
    path, offsets = index_test(args.data, args.dim)
    offsets = offsets[:args.limit]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rows, curves, device = [], [], None
    start = perf_counter()
    with (out / "trajectories.csv").open("w", newline="", encoding="utf8") as f:
        for i, offset in enumerate(offsets, 1):
            try:
                x = read_scene(path, offset, args.dim)
                with tempfile.TemporaryDirectory(dir=out) as temp:
                    result, series, adapter = gpu_scene(exe, Path(temp), x, args.short)
            except Exception as exc:
                raise RuntimeError(f"Trajectory {i} failed") from exc
            if device is None:
                device = adapter
                print(f"{spec.name} on {device}", flush=True)
            elif adapter != device:
                raise RuntimeError(f"GPU adapter changed at trajectory {i}")
            row = dict(trajectory=i, **result)
            if not rows:
                writer = csv.DictWriter(f, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            f.flush()
            rows.append(row)
            curves.append(series)
            print(f"{i}/{len(offsets)}  N={row['particles']}  "
                  f"GPU {row['gpu_ms_per_step']:.5f} ms/step", flush=True)
    elapsed = perf_counter() - start
    if exe_hash != sha256(exe) or shaders != shader_hashes(exe, args.dim):
        raise RuntimeError("Executable or adjacent shaders changed during the test")
    full = len(rows) == spec.scenes
    if full:
        check_sizes(args.dim, [r["particles"] for r in rows])
    write_curves(out / "curves.csv", curves, args.short)
    summary = dict(
        dataset=spec.name, test_sha256=spec.sha256, exe=exe.name, exe_sha256=exe_hash,
        shaders_sha256=shaders, gpu_name=device, gpu_timing=timing(rows),
        dimension=args.dim, split="test", trajectories=len(rows), full_split=full,
        particle_total=sum(r["particles"] for r in rows),
        protocol="15 x 20 reset" if args.short else "300 autoregressive",
        dt_seconds=0.0025, workers=1, batch_wall_s=elapsed,
        timing_scope="D3D timestamp spans from the host summed over 300 predicted steps per scene. "
                     "One pass. Percentiles describe scene averages. Scaling uses a linear fit "
                     "with an intercept over the observed particle counts. Process time separately "
                     "includes startup and file I/O. Published TRACE timings are not paired.",
        stats={key: stats([r[key] for r in rows]) for key in rows[0] if key != "trajectory"})
    report = json.dumps(summary, indent=2, allow_nan=False)
    (out / "summary.json").write_text(report + "\n", encoding="utf8")
    print(report)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--dim", type=int, choices=[2, 3], required=True)
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True, help="New output directory")
    p.add_argument("--workers", type=int, choices=[1], default=1)
    p.add_argument("--limit", type=int, help="First N scenes only for a pilot")
    p.add_argument("--short", action="store_true", help="2D reset protocol")
    args = p.parse_args()
    if args.limit is not None and not 1 <= args.limit <= SPLITS[args.dim].scenes:
        p.error("Limit is out of range")
    if args.short and args.dim != 2:
        p.error("The published short benchmark is 2D only")
    evaluate(args)


if __name__ == "__main__":
    main()
