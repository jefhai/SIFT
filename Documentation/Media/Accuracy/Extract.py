"""Replay the frozen graph model and verify the captured series before rendering."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np

home = Path(__file__).resolve().parents[3]
archive = home / "Approaches/10-EXAMM-7/Results/Sand"
sys.path.insert(0, str(home / "Approaches/09-EXAMM-6/Paper"))
from evaluate import predict, score_scene
from records import index_test, read_scene, sha256


def table(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def replay(dim, short=False):
    tag = str(dim) + ("-short" if short else "")
    folder = archive / ("Graph-" + tag)
    info = json.loads((folder / "summary.json").read_text(encoding="utf8"))
    if sha256(args.exe) != info["exe_sha256"]:
        raise ValueError("Use the archived Graph.exe build for this replay")
    scenes = table(folder / "trajectories.csv")
    source, offsets = index_test(args.data, dim)
    if len(offsets) != len(scenes):
        raise ValueError("Incomplete archived scenes")

    def one(index):
        x = read_scene(source, offsets[index], dim)
        with tempfile.TemporaryDirectory(dir=args.work) as tmp:
            def run(seed, horizon):
                return predict(args.exe.resolve(), Path(tmp), seed, horizon)
            scores, curves = score_scene(x, run, short)
        for key, value in scores.items():
            if key != "process_wall_s":
                np.testing.assert_allclose(value, float(scenes[index][key]), rtol=1e-7, atol=1e-9)
        return curves

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(one, range(len(scenes))))
    aggregate = table(folder / "curves.csv")
    arrays = {k:np.stack([r[k] for r in results]).astype(float) for k in results[0]}
    for name, array in arrays.items():
        for key, p in (("median", 50), ("q25", 25), ("q75", 75)):
            reference = [float(row[name + "_" + key]) for row in aggregate]
            np.testing.assert_allclose(np.percentile(array, p, axis=0), reference, rtol=1e-7, atol=1e-9)
        print(tag, name, array.shape, array.min(), array.max(), flush=True)
    np.savez_compressed(args.work / (tag + ".npz"), **arrays)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--dim", required=True, type=int, choices=[2,3])
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    replay(args.dim)
    if args.dim == 2:
        replay(2, True)
