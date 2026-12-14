"""Continue training the evolved edge cell, remove whole inputs, then recover."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import torch
from torch.nn import functional as F

from Edge import EdgeCell
from Pairs import load_model
from Prune import prune, required
from Sequences import checkpoint, read

HERE = Path(__file__).resolve().parent


def response(decoder, memory, u):
    n, t, _ = decoder(memory.flatten(0, 1), u[..., :128].flatten(0, 1))
    return torch.cat([n, t], -1).reshape(*u.shape[:2], -1)


def objective(cell, batch, decoder, scale):
    # Each forward uses its own preceding memory, including the delayed nodes.
    p = cell.sequence(batch['u'], batch['birth'])
    sq = (p - batch['teacher']).square().mean(-1)
    memory = .5*sq.mean() + .25*sq[:, :4].mean() + .25*sq[:, -8:].mean()
    pred = response(decoder, p, batch['u'])
    force = F.smooth_l1_loss((pred-batch['forces'])/scale, torch.zeros_like(pred))
    return memory + .20*force, memory, force


@torch.no_grad()
def metrics(cell, batch, decoder, scale):
    return [float(z) for z in objective(cell, batch, decoder, scale)]


@torch.no_grad()
def narrower(cell, drop):
    # Build a smaller dense projection and a physically smaller RNN graph.
    keep = [i for i in range(cell.P.size(1)) if i != drop]
    graph = prune(cell.core.to_graph(), keep)
    return EdgeCell(graph, dict(P=cell.P[:, keep], b=cell.b[keep], mu=cell.mu,
                                encode=cell.encode, decode=cell.decode))


def remove(cell, target, fit, decoder, scale, indices, log):
    # Rank channels by actual loss after removal. Rerank after each cut.
    sample = {k: v[::4] for k, v in fit.items()}
    while len(indices) > target:
        protected = required(cell.core.graph)
        choices = []
        for i in range(len(indices)):
            if i not in protected:
                candidate = narrower(cell, i)
                choices.append((metrics(candidate, sample, decoder, scale)[0], i, candidate))
        loss, drop, cell = min(choices, key=lambda x:x[:2])
        log.append(dict(removed=indices.pop(drop), fit_loss=loss, kept=indices.copy()))
    return cell


def recover(cell, steps, fit, select, decoder, scale):
    opt = torch.optim.Adam([dict(params=cell.core.parameters(), lr=.005),
                            dict(params=[cell.P,cell.b], lr=.00012),
                            dict(params=[cell.mu,cell.decode], lr=.0015)])
    decay = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=.000025)
    best, curve = float('inf'), []
    for step in range(steps+1):
        if step % 40 == 0 or step == steps:
            score = metrics(cell, select, decoder, scale)
            curve.append([step, *score])
            if score[0] < best:
                best, state = score[0], deepcopy(cell.state_dict())
        if step == steps:
            break
        ii = torch.randint(len(fit['u']), (64,))
        batch = {k: v[ii] for k,v in fit.items()}
        opt.zero_grad(set_to_none=True)
        objective(cell, batch, decoder, scale)[0].backward()
        torch.nn.utils.clip_grad_norm_(cell.parameters(), 1., error_if_nonfinite=True)
        opt.step()
        decay.step()
    cell.load_state_dict(state)
    return curve


def train(ref, pairs, out, dim, steps):
    torch.manual_seed(15200 + dim)
    digest = checkpoint(ref, dim)
    model, _ = load_model(ref, dim)
    model.requires_grad_(False)
    decoder = model.force_decoder
    fit, select = [read(pairs, dim, role) for role in ('fit','select')]
    for batch in (fit, select):
        batch['forces'] = response(decoder, batch['teacher'], batch['u'])
    scale = fit['forces'].std(dim=(0,1)).clamp_min(1.e-8)
    original = HERE/'Results/Full'/f'D{dim}'/'edge.json'
    cell = EdgeCell.load(original, dim, digest)
    kept = list(range(cell.P.size(1)))
    log = dict(dim=dim, seed=15200+dim, steps_per_stage=steps, source='Full',
               columns=['step','objective','memory_mse','force_huber'], stages=[])
    for width in (12, 8, 4):
        changes = []
        cell = remove(cell, width, fit, decoder, scale, kept, changes)
        curve = recover(cell, steps, fit, select, decoder, scale)
        dest = out/f'Width{width}'/f'D{dim}'
        dest.mkdir(parents=True, exist_ok=False)
        cell.export(dest/'edge.json', dim, digest)
        restored = EdgeCell.load(dest/'edge.json', dim, digest)
        score = metrics(restored, select, decoder, scale)
        assert score[0] == min(row[1] for row in curve)
        log['stages'].append(dict(width=width, kept=kept.copy(), cuts=changes, curve=curve,
                                  selection=score, coefficients=sum(v.numel() for v in cell.parameters())+cell.encode.numel()))
        (out/f'train{dim}.json').write_text(json.dumps(log,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
        print(dim, width, score, flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('ref','pairs','out'):
        cli.add_argument(name, type=Path)
    cli.add_argument('--steps', type=int, default=600)
    args = cli.parse_args()
    torch.set_num_threads(2)
    for d in (2,3):
        train(args.ref,args.pairs,args.out,d,args.steps)
