"""Compile the frozen export, run the original Sand scorer and audit long rollouts."""
import argparse
import csv
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

here = Path(__file__).resolve().parent
model = here.parent
harness = model.parent / '09-EXAMM-6' / 'Paper'
sys.path[:0] = [str(harness), str(model / 'Train')]
from Export import emit, edges
from Export import export
from records import sha256
import evaluate


def source_hashes(arm):
    paths=['Features.h','Contacts.hlsl','EXAMM10.cpp','Paper/Frozen.cpp','Paper/Run.py','Evolution/Window.cpp','Train/Emit.py','Train/Export.py']
    paths+=['Train/'+arm+'/'+s for s in ['motion.json','gate.json','edge.json','Gate.hlsl','Motion.hlsl','SandEdge.hlsl','Edge.hlsl']]
    return {k:sha256(model/k) for k in paths}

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
    arm=args.arm
    folder=model/'Train'/arm
    export(arm)
    initial=source_hashes(arm)
    if sha256(model/'Features.h')!=sha256(model.parent/'11-EXAMM-8'/'Features.h'):
        raise ValueError('Shared encoder mismatch')
    if 'layer<2' not in (model/'EXAMM10.cpp').read_text():
        raise ValueError('Message count mismatch')
    flags=['-std=c++20','-O3','-static','-Wall','-Wextra','-Wl,--threads=1']
    exe=out/'Frozen.exe'
    subprocess.run([args.compiler,*flags,'-I',str(folder),str(here/'Frozen.cpp'),'-o',str(exe)],check=True)
    provenance=dict(sha256=initial,exe_sha256=sha256(exe),flags=flags,rounds=2,
                    arm=arm,dt=.0025,scale_mm=[3.6,6.8],
                    compiler=subprocess.check_output([args.compiler,'--version'],text=True).splitlines()[0],
                    numpy=np.__version__,python=sys.version.split()[0])
    (out/'Provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    if args.validation:
        from Validate import validate
        validate(exe,args.validation.resolve(),out)
        return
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
    if source_hashes(arm) != initial:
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
    parser.add_argument('--arm',choices=['DEM','MPM','Hybrid'],required=True)
    parser.add_argument('--validation',type=Path)
    run(parser.parse_args())
