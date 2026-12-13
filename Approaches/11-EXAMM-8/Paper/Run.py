"""Compile the frozen export, run the original Sand scorer and audit long rollouts."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

here = Path(__file__).resolve().parent
model = here.parent
harness = model.parent / '09-EXAMM-6' / 'Paper'
sys.path[:0] = [str(harness), str(model / 'Train')]
from Emit import emit
from records import sha256
import evaluate


def source_hashes(root=model):
    paths = ['Train/Window.cpp', 'Features.h', 'Train/Emit.py', 'Train/motion.json',
             'Motion.hlsl', 'Gate/Gate.hlsl', 'Gate/gate.json', 'Paper/Frozen.cpp']
    return {k: sha256(root / k) for k in paths}


def fit_source(out):
    """Recreate the archived Fit build in the result folder without changing the player."""
    root = out / 'FitSource'
    for filename in source_hashes():
        dest = root / filename
        dest.parent.mkdir(parents=True, exist_ok=True)
        if filename == 'Train/motion.json':
            shutil.copyfile(here / 'Fit' / 'motion.json', dest)
        elif filename != 'Motion.hlsl':
            shutil.copyfile(model / filename, dest)
    graph = json.loads((root / 'Train' / 'motion.json').read_text())
    (root / 'Motion.hlsl').write_bytes(emit(graph).encode())
    return root


def diagnostics(pred, truth):
    """Reporting only. The executable has already completed before this runs."""
    dim = pred.shape[2]
    side = np.float32(.8 if dim == 2 else .6)
    result = {}
    for prefix, x in [('prediction', pred), ('reference', truth)]:
        # Test centre positions against the box, without a radius inset.
        out = np.logical_or(x[1:] < 0, x[1:] > side).any(axis=-1)
        result[prefix + '_ever_outside'] = int(out.any(axis=0).sum())
        result[prefix + '_end_outside'] = int(out[-1].sum())
        result[prefix + '_max_excursion'] = float(max(0., -x[1:].min(), x[1:].max()-side))
        result[prefix + '_final_static_ids'] = int((x[-1] == x[-2]).all(axis=1).sum())
        result[prefix + '_peak_energy_step'] = int(1 + np.square(np.diff(x, axis=0)).sum(
            axis=(1, 2), dtype=np.float64).argmax())
    return result


def run(args):
    out = args.out.resolve()
    out.mkdir(exist_ok=False, parents=True)
    root = fit_source(out) if args.fit else model
    initial = source_hashes(root)
    graph = json.loads((root / 'Train' / 'motion.json').read_text())
    if emit(graph) != (root / 'Motion.hlsl').read_text():
        raise ValueError('Motion shader and selected weights disagree')
    flags = ['-std=c++20', '-O3', '-static', '-Wall', '-Wextra', '-Wl,--threads=1']
    exe = out / 'Frozen.exe'
    subprocess.run([args.compiler, *flags, str(root / 'Paper' / 'Frozen.cpp'), '-o', str(exe)], check=True)
    provenance = dict(sha256=initial, exe_sha256=sha256(exe), flags=flags,
                      compiler=subprocess.check_output([args.compiler, '--version'], text=True).splitlines()[0],
                      numpy=np.__version__, python=sys.version.split()[0])
    original = evaluate.score_scene

    def with_audit(x, predict, short):
        if short:
            return original(x, predict, short)
        audit = {}

        def observe(seed, steps):
            pred, wall = predict(seed, steps)
            audit.update(diagnostics(pred, x[1:302]))
            return pred, wall

        # The unmodified scorer sees identical predictions and reference frames.
        row, curves = original(x, observe, short)
        return dict(**row, **audit), curves

    evaluate.score_scene = with_audit
    paths = []
    try:
        for tag in ['2', '2-short', '3']:
            dest = out / ('Frozen-' + tag)
            paths.append(str(dest))
            evaluate.evaluate(argparse.Namespace(dim=int(tag[0]), data=args.data, exe=exe,
                                                 workers=args.workers, out=dest, limit=None,
                                                 short=tag.endswith('short')))
    finally:
        evaluate.score_scene = original
    if source_hashes(root) != initial:
        raise ValueError('Export or source changed during evaluation')
    (out / 'Provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')
    subprocess.run([sys.executable, '-B', str(harness / 'compare.py'), *paths,
                    '--out', str(out / 'Frozen.json')], check=True)
    for folder in (paths[0], paths[-1]):
        with (Path(folder) / 'trajectories.csv').open(newline='') as f:
            rows = list(csv.DictReader(f))
        for key in ['particles', 'prediction_ever_outside', 'reference_ever_outside',
                    'prediction_end_outside', 'reference_end_outside', 'prediction_final_static_ids']:
            print(Path(folder).name, key, sum(int(r[key]) for r in rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', default='clang++.exe')
    parser.add_argument('--data', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--fit', action='store_true', help='Replay the archived Fit export')
    run(parser.parse_args())
