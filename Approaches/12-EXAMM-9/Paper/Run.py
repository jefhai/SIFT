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
from Probe import probe
from records import sha256
import evaluate


def source_hashes(root=model):
    paths = ['Evolution/Window.cpp', 'Features.h', '../11-EXAMM-8/Features.h',
             'Train/Emit.py','Train/Export.py','Train/motion.json','Train/edge.json',
             'Motion.hlsl','Edge.hlsl','Contacts.hlsl','EXAMM9.cpp',
             '../11-EXAMM-8/Gate/Gate.hlsl','../11-EXAMM-8/Gate/gate.json',
             'Paper/Frozen.cpp','Paper/Run.py','Paper/Probe.py']
    if '#include "Gate.hlsl"' in (root/'Contacts.hlsl').read_text():
        paths.append('Gate.hlsl')
    return {k: sha256(root / k) for k in paths}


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
    root = model
    initial = source_hashes(root)
    graph = json.loads((root / 'Train' / 'motion.json').read_text())
    if emit(graph) != (root / 'Motion.hlsl').read_text():
        raise ValueError('Motion shader and selected weights disagree')
    edge = json.loads((root/'Train/edge.json').read_text())
    if edges(edge) != (root/'Edge.hlsl').read_text():
        raise ValueError('Edge shader and selected weights disagree')
    if initial['Features.h'] != initial['../11-EXAMM-8/Features.h']:
        raise ValueError('The CPU feature declaration differs from the deployed encoder')
    shader=(root/'Contacts.hlsl').read_text()
    if ('if(!activeNode(' not in shader
            or 'motion[id]=float4(step,any(step!=0.f)?1.f:0.f)' not in shader):
        raise ValueError('Check message order or gate before evaluating')
    legacy='Gate.hlsl' not in initial
    old=model.parent/'11-EXAMM-8/Gate'
    gate=json.loads((old/'gate.json').read_text())
    selected=(old/'Gate.hlsl' if legacy else root/'Gate.hlsl').read_text()
    marker=r'return score>([0-9eE.+-]+)f;'
    cut=float(re.search(marker,selected).group(1))
    original_gate=(old/'Gate.hlsl').read_text().replace('SIFT_GATE_8','SIFT_GATE_9')
    if re.sub(marker,'',selected.replace('SIFT_GATE_8','SIFT_GATE_9'))!=re.sub(marker,'',original_gate):
        raise ValueError('Verify changes to the learned activity gate')
    gate['cut']=cut
    summed=('float3 q=p.xyz+dx*.001;' in shader and 'surfaceMessage(q.y/p.w)' in shader
            and 'surfaceMessage((.032-l)/p.w)' in shader)
    if not summed and 'Surface wall=boundary(p.xyz+dx*.001)' not in shader:
        raise ValueError('Unknown order of pair and wall messages')
    driver=(root/'EXAMM9.cpp').read_text()
    rounds=int(re.search(r'for\(int layer=0;layer<(\d+);',driver).group(1))
    if f'layer=={rounds-1}?finish.Get()' not in driver:
        raise ValueError('Message and publication rounds disagree')
    flags = ['-std=c++20', '-O3', '-static', '-Wall', '-Wextra', '-Wl,--threads=1',
             '-DEDGE_ROUNDS='+str(rounds)]
    if legacy:flags.append('-DLEGACY_GATE')
    if summed:flags.append('-DSUM_SURFACES')
    exe = out / 'Frozen.exe'
    subprocess.run([args.compiler, *flags, str(root / 'Paper' / 'Frozen.cpp'), '-o', str(exe)], check=True)
    checks = probe(out,exe,graph,edge,rounds,gate,summed)
    provenance = dict(sha256=initial, exe_sha256=sha256(exe), flags=flags, rounds=rounds, probes=checks,
                      summed_surfaces=summed,gate_cut=cut,
                      compiler=subprocess.check_output([args.compiler, '--version'], text=True).splitlines()[0],
                      numpy=np.__version__, python=sys.version.split()[0])
    if args.probe_only:
        (out / 'Provenance.json').write_text(json.dumps(provenance, indent=2)+'\n')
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
    parser.add_argument('--probe-only', action='store_true', help='Build the executable and test synthetic trajectories only')
    run(parser.parse_args())
