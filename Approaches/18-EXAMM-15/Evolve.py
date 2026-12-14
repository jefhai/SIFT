"""Evolution sees cached pair histories only. No particle integration or scene rollout."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from Edge import EdgeCell, fit_maps
from Pairs import load_model
from Search.Host import names, search
from Sequences import checkpoint, read


def tensors(batch, maps):
    u, birth, y = (batch[k] for k in ('u', 'birth', 'teacher'))
    x = u @ maps['P'] + maps['b']
    code = (y - maps['mu']) @ maps['encode']
    first = (birth - maps['mu']) @ maps['encode']
    prev = torch.cat([first[:, None], code[:, :-1]], 1)
    return torch.cat([x, prev, code], 2).numpy()


def fixtures(path, fit, select, maps):
    path.mkdir(parents=True)
    for tag, group in [('train', fit), ('valid', select)]:
        # Subsample evenly across scenes for native BPTT. The external fitness
        # evaluates every selection sequence in closed loop.
        a = tensors(group, maps)
        a = a[::max(1, len(a)//64)].astype('<f4')
        a.tofile(path / (tag + '.bin'))
        if tag == 'train':
            np.savetxt(path / 'schema.csv', a[0], delimiter=',', header=','.join(names(maps['encode'].size(1))), comments='')
        else:
            # The legacy profile mask only controls unused host diagnostics.
            np.ones(a.shape[:2], 'u1').tofile(path / 'valid.mask')


def loss(cell, batch):
    diff = cell.sequence(batch['u'], batch['birth']) - batch['teacher']
    sq = diff.square().mean(-1)
    # Weight first updates and accumulated drift explicitly.
    return .5 * sq.mean() + .25 * sq[:, :4].mean() + .25 * sq[:, -8:].mean()


def refine(cell, fit, select, steps):
    # Fit only the selected cell. All upstream parameters stay frozen.
    opt = torch.optim.Adam([dict(params=cell.core.parameters(), lr=.013),
                            dict(params=[cell.P, cell.b], lr=.00065),
                            dict(params=[cell.mu, cell.decode], lr=.005)])
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=.0001)
    best, curve = float('inf'), []
    for i in range(steps+1):
        if i % 20 == 0 or i == steps:
            with torch.no_grad():
                v = float(loss(cell, select))
            curve.append([i, v])
            if v < best:
                best, state = v, deepcopy(cell.state_dict())
        if i == steps:
            break
        idx = torch.randint(len(fit['u']), (96,))
        opt.zero_grad(set_to_none=True)
        loss(cell, {k: x[idx] for k, x in fit.items()}).backward()
        torch.nn.utils.clip_grad_norm_(cell.parameters(), 1., error_if_nonfinite=True)
        opt.step()
        schedule.step()
    cell.load_state_dict(state)
    return curve


def evolve(ref, data, exe, out, d, budget, steps, rank=8):
    seed = 15000+d
    torch.manual_seed(seed)
    start = perf_counter()
    model, _ = load_model(ref, d)
    model.requires_grad_(False)
    fit = read(data, d, 'fit')
    select = read(data, d, 'select')
    maps = fit_maps(model.edge_memory.gru, fit, rank)
    fixtures(out / 'Fixtures', fit, select, maps)

    @torch.no_grad()
    def score(graph):
        return float(loss(EdgeCell(graph, maps), select))

    tic = perf_counter()
    graph = search(exe, out / 'Fixtures', out / 'Search', score, seed, budget, iterations=3, rank=rank)
    elapsed = perf_counter() - tic
    cell = EdgeCell(graph, maps)
    curve = refine(cell, fit, select, steps)
    digest = checkpoint(ref, d)
    dest = out / 'edge.json'
    cell.export(dest, d, digest)
    restored = EdgeCell.load(dest, d, digest)
    with torch.no_grad():
        assert float(loss(cell, select)) == min(v for i, v in curve)
        y = cell.sequence(select['u'], select['birth'])
        z = restored.sequence(select['u'], select['birth'])
        torch.testing.assert_close(y, z, atol=3e-5, rtol=1.e-5)
        parity = float((y-z).abs().max())
    report = dict(dim=d, rank=rank, reload_max_abs=parity, selection=json.loads((out / 'Search/audit.json').read_text()),
                  bptt_steps=steps, curve=curve, evolution_seconds=elapsed,
                  elapsed_seconds=perf_counter()-start)
    (out / 'training.json').write_text(json.dumps(report, indent=2)+'\n')
    print(d, 'winner', graph['id'], 'selection MSE', curve[0][1], '->', min(v for i,v in curve), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('ref', 'pairs', 'exe', 'out'):
        p.add_argument(name, type=Path)
    p.add_argument('--budget', type=int, default=48)
    p.add_argument('--steps', type=int, default=400)
    p.add_argument('--rank', type=int, choices=(8, 16), default=8)
    a = p.parse_args()
    torch.set_num_threads(2)
    for d in (2, 3):
        evolve(a.ref, a.pairs, a.exe, a.out / f'D{d}', d, a.budget, a.steps, a.rank)
