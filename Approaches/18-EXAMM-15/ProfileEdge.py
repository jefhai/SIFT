"""Measure the edge-GRU fraction of a complete CPU TRACE rollout."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from types import MethodType

import torch
from Pairs import load_model, position, near
from Sequences import PLAN


@torch.no_grad()
def profile(ref, data, d, steps, repeat):
    model, cfg = load_model(ref, d)
    model._find_edges = MethodType(near, model)
    case = PLAN[d]['audit'][0]
    x = position(data, 'valid', d, case)
    pos = torch.tensor(x[1])
    vel = torch.tensor(x[1] - x[0])
    types = torch.zeros(len(pos), dtype=torch.long)
    r = pos.new_full((len(pos),), cfg['radius'])

    def run(n):
        return model.rollout(pos, vel, types, r, n_steps=n, dt=cfg['dt'],
                             box_size=cfg['box_size'], contact_projection=True)

    # Synchronous CPU calls only. CUDA requires events instead of wall time.
    elapsed = []
    counts = []
    def before(module, inputs):
        counts.append(len(inputs[0]))
        elapsed.append(perf_counter())

    def after(module, inputs, output):
        elapsed[-1] = perf_counter() - elapsed[-1]

    run(2)
    hooks = [model.edge_memory.gru.register_forward_pre_hook(before),
             model.edge_memory.gru.register_forward_hook(after)]
    trials = []
    try:
        for _ in range(repeat):
            elapsed.clear()
            counts.clear()
            t0 = perf_counter()
            run(steps)
            total = perf_counter()-t0
            if len(counts) != steps:
                raise RuntimeError('Unexpected edge update count')
            frac = sum(elapsed)/total
            trials.append(dict(frame_ms=1000*total/steps, gru_ms=1000*sum(elapsed)/steps,
                               fraction=frac, edges=sum(counts), zero_cost_ceiling=1/(1-frac)))
    finally:
        for hook in hooks:
            hook.remove()
    return dict(device='cpu', threads=torch.get_num_threads(), torch=torch.__version__, dim=d,
                case=case, particles=len(pos), steps=steps, trials=trials)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('ref','data','output'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    torch.set_num_threads(2)
    result = [profile(args.ref,args.data,d,n,2) for d,n in [(2,64),(3,32)]]
    with args.output.open('x', encoding='utf8', newline='\n') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
