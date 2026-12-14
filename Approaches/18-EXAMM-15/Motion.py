"""Post-search calibration against observed MPM acceleration, never a rollout."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from types import MethodType

import torch
from torch.nn import functional as F

from Edge import EdgeCell, replace_gru
from Evolve import loss
from Pairs import load_model, near, position
from Sequences import PLAN, checkpoint, read


def forward_window(model, cfg, x, t, history):
    """Replay observed edges with gradients. Decode only the final observed graph."""
    n = x.shape[1]
    types = torch.zeros(n, dtype=torch.long)
    radius = x.new_full((n,), cfg['radius'])
    carry, ids = None, None
    for k in range(max(1, t-history), t):
        _, ij, attr, keys, _, _ = model._build_graph(x[k], x[k]-x[k-1], types, radius)
        prev, ids = model._carry_memory(attr, keys, carry, ids)
        carry = (model.edge_memory.update(prev, model.edge_encoder(attr), edge_index=ij)
                 if len(attr) else prev)
    pred = model(x[t], x[t]-x[t-1], types, radius, edge_memory_state=carry,
                 edge_id_map=ids, training_noise=False)
    target = model.accel_norm.normalize((x[t+1]-x[t]) - (x[t]-x[t-1]))
    return F.smooth_l1_loss(pred['accel'], target)


def tune(ref, data, pairs, run, dest, d, steps):
    torch.manual_seed(15100+d)
    model, cfg = load_model(ref, d)
    model.requires_grad_(False)
    digest = checkpoint(ref, d)
    student = EdgeCell.load(run / 'edge.json', d, digest)
    model.edge_memory = replace_gru(model.edge_memory, student)
    model._find_edges = MethodType(near, model)
    trainable = [p for p in model.parameters() if p.requires_grad]
    assert {id(p) for p in trainable} == {id(p) for p in student.parameters()}
    opt = torch.optim.Adam([dict(params=student.core.parameters(), lr=.002),
                            dict(params=[student.P, student.b], lr=.00012),
                            dict(params=[student.mu, student.decode], lr=.001)])
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=.00003)
    scenes = [torch.from_numpy(position(data, 'train', d, i)) for i in PLAN[d]['fit']]
    fit = read(pairs, d, 'fit')
    sel = read(pairs, d, 'select')
    dest.mkdir(parents=True, exist_ok=False)
    start = perf_counter()
    curve = []
    for i in range(steps):
        # Consecutive ground truth, including births. Cycle through early,
        # flowing and late frames in each scene. No future input to the model.
        x = scenes[i % len(scenes)]
        t = 1 + ((i//len(scenes))*73 + (i % len(scenes))*19) % 300
        opt.zero_grad(set_to_none=True)
        motion = forward_window(model, cfg, x, t, history=4)
        idx = torch.randint(len(fit['u']), (64,))
        memory = loss(student, {k: a[idx] for k, a in fit.items()})
        (motion + .2*memory).backward()
        torch.nn.utils.clip_grad_norm_(trainable, 1., error_if_nonfinite=True)
        opt.step()
        schedule.step()
        curve.append([PLAN[d]['fit'][i % len(scenes)], t, float(motion.detach()), float(memory.detach())])
    student.export(dest/'edge.json', d, digest)
    with torch.no_grad():
        restored = EdgeCell.load(dest/'edge.json', d, digest)
        assert float(loss(student, sel)) == float(loss(restored, sel))
        report = dict(dim=d, steps=steps, seconds=perf_counter()-start, selection_mse=float(loss(restored, sel)),
                      fields=['train_case','frame','motion_smooth_l1','memory_mse'], curve=curve)
    (dest/'calibration.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(d, steps, 'MPM frames', report['seconds'], 'seconds', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('ref','data','pairs','run','dest'):
        p.add_argument(name, type=Path)
    p.add_argument('--steps', nargs=2, type=int, default=[160, 16])
    a = p.parse_args()
    torch.set_num_threads(2)
    for d, steps in enumerate(a.steps, 2):
        if steps:
            tune(a.ref, a.data, a.pairs, a.run / f'D{d}', a.dest / f'D{d}', d, steps)
