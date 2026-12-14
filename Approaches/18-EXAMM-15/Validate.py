"""Validate only after topology selection and weight refinement have ended."""
import argparse
import json
import statistics
from pathlib import Path
from time import perf_counter

import torch

from Edge import EdgeCell, replace_gru
from Pairs import load_model
from Rollout import compare
from Sequences import checkpoint, read, PLAN


def errors(a, b):
    err = (a - b).square()
    return dict(rmse=float(err.mean().sqrt()), first4=float(err[:, :4].mean().sqrt()),
                last8=float(err[:, -8:].mean().sqrt()))


@torch.no_grad()
def bench(gru, student, batch):
    # Charge the student for both projections, all state updates and readout.
    # Both cases get ready-to-use state. Birth and attention are outside timing.
    u = batch['u'].flatten(0, 1).contiguous()
    m = torch.cat((batch['birth'][:, None], batch['teacher'][:, :-1]), 1).flatten(0, 1)
    hx = student.start(m)
    funcs = dict(gru=lambda: gru(u, m), examm=lambda: student.read(student(u, hx)))
    timings = {k: [] for k in funcs}
    for i in range(27):
        for name in list(funcs)[::1 if i%2 else -1]:
            tic = perf_counter()
            result = funcs[name]()
            ms = (perf_counter()-tic)*1000
            assert result.shape == m.shape and result.isfinite().all()
            if i >= 5:
                timings[name].append(ms)
    median = {k: statistics.median(v) for k, v in timings.items()}
    return dict(batch=len(m), samples=len(timings['gru']), median_ms=median,
                speedup=median['gru']/median['examm'])


@torch.no_grad()
def audit(ref, pairs, run, data, out, dim, steps):
    model, _ = load_model(ref, dim)
    original = model.edge_memory
    gru = original.gru
    student = EdgeCell.load(run / 'edge.json', dim, checkpoint(ref, dim))
    replacement = replace_gru(original, student)
    batch = read(pairs, dim, 'audit')
    y = student.sequence(batch['u'], batch['birth'])
    truth = batch['teacher']
    # A memoryless GRU ablation on the same teacher inputs. Zero history after birth.
    cold = torch.stack([gru(u, batch['birth'] if t == 0 else torch.zeros_like(batch['birth']))
                        for t, u in enumerate(batch['u'].unbind(1))], 1)
    # Count active native weights plus input, birth and readout transforms.
    graph = student.core.graph
    params = graph['parameters'] + sum(getattr(student,k).numel() for k in ('P','b','decode','mu','encode'))
    result = dict(dim=dim, tracks=len(y), samples=len(y)*y.size(1), teacher_hidden=errors(y, truth),
                  zero_history_hidden=errors(cold, truth), words=dict(gru=16, examm=student.width),
                  coefficients=dict(gru=sum(p.numel() for p in gru.parameters()), examm=params),
                  cpu_cell=bench(gru, student, batch))
    if steps:
        result['forecast'] = compare(ref, data, dim, PLAN[dim]['audit'][0], steps, replacement, reset=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(out, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('ref', 'pairs', 'run', 'data', 'out'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--steps', nargs=2, type=int, default=[64, 32])
    args = parser.parse_args()
    torch.set_num_threads(2)
    args.out.mkdir(parents=True, exist_ok=False)
    for d, steps in enumerate(args.steps, 2):
        audit(args.ref, args.pairs, args.run / f'D{d}', args.data, args.out / f'D{d}.json', d, steps)
