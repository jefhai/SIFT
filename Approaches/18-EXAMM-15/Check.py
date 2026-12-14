"""Verify the surrogate and the substitution against the pinned TRACE code."""
import argparse
from pathlib import Path
from types import MethodType

import numpy as np
import torch

from Edge import EdgeCell, replace_gru
from Pairs import load_model, near, position, sample
from Sequences import PLAN, checkpoint


@torch.no_grad()
def check(ref, data, run, d):
    plan = PLAN[d]
    assert not set(plan['fit']).intersection(plan['select'])
    model, cfg = load_model(ref, d)
    teacher = model.edge_memory
    old = {k: v.clone() for k, v in model.state_dict().items()}
    x = position(data, 'valid', d, plan['audit'][0])
    a = sample(model, cfg, x, 128, 823)
    b = sample(model, cfg, x, 128, 823)
    assert all(np.array_equal(a[k], b[k]) for k in a)
    p = torch.from_numpy(x)
    r = p.new_full((p.size(1),), cfg['radius'])
    kind = torch.zeros(len(r), dtype=torch.long)
    for factor in (model.skin_factor, 2.):
        pair = model._find_edges(p[1, :512], r[:512], factor)
        test = near(model, p[1, :512], r[:512], factor)
        assert all(torch.equal(u,v) for u,v in zip(pair, test))
    model._find_edges = MethodType(near, model)
    # Compare against all incident neighbors of every particle at these frames.
    i, j, start = a['key'].T
    assert (start == 1).any() and (start > 1).any()
    peak = 0.
    for t in (1, 16, int(start.max())):
        _, ij, attr, ids, _, _ = model._build_graph(p[t], p[t]-p[t-1], kind, r)
        u = model.edge_encoder(attr)
        ctx = teacher._spatial(u, ij)
        ix = np.flatnonzero((start <= t) & (start + 32 > t))
        wanted = torch.tensor(i[ix]*len(r) + j[ix])
        k = torch.searchsorted(ids, wanted)
        assert torch.equal(ids[k], wanted)
        for name, source in [('attr',attr), ('latent',u), ('context',ctx)]:
            y = torch.from_numpy(a[name][ix, t-start[ix]])
            peak = max(peak, float((source[k]-y).abs().max()))
    assert peak < 2.e-5

    cell = EdgeCell.load(run / f'D{d}/edge.json', d, checkpoint(ref,d))
    model.edge_memory = mem = replace_gru(teacher, cell)
    assert not any(isinstance(block, torch.nn.GRUCell) for block in model.modules())
    for key, value in old.items():
        if not key.startswith('edge_memory.gru.'):
            assert torch.equal(value, model.state_dict()[key]), key
    # New pair, continuing pair, reordered rows, gap, then rebirth.
    attrs = torch.from_numpy(a['attr'][:3,0])
    pairs = torch.tensor([[0,0,1],[1,2,2]])
    s, keys = model._carry_memory(attrs, torch.tensor([1,2,5]), None, None)
    h = model.edge_encoder(attrs)
    carry = mem.update(s, h, edge_index=pairs)
    inputs = torch.cat([h, teacher._spatial(h, pairs)], 1)
    assert torch.equal(carry, cell(inputs, cell.start(teacher.initialize(attrs))))
    assert mem.current(carry).shape == (3,16)
    moved, mapping = model._carry_memory(attrs[[2,0]], torch.tensor([5,1]), carry, keys)
    assert torch.equal(moved, carry[[2,0]])
    again, _ = model._carry_memory(attrs, torch.tensor([1,2,5]), moved, mapping)
    assert torch.equal(again[1], s[1]) and torch.equal(again[[0,2]], carry[[0,2]])
    empty, ids = model._carry_memory(attrs[:0], torch.empty(0,dtype=torch.long), again, keys)
    assert mem.current(empty).shape == (0,16) and ids == {}
    print(d, 'parity, repeatability, frozen weights, ID remap and rebirth passed. Peak error', peak)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('ref', 'data', 'run'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    torch.set_num_threads(2)
    for dimension in PLAN:
        check(args.ref, args.data, args.run, dimension)
