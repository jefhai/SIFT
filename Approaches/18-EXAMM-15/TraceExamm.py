"""Run the released TRACE simulator with its internal GRU replaced by EXAMM-15."""
import argparse
from pathlib import Path
import json
from types import MethodType

import numpy as np
import torch

from Edge import EdgeCell, replace_gru
from Pairs import load_model, near, position
from Sequences import checkpoint, PLAN

HERE = Path(__file__).resolve().parent


def load_trace_examm(ref, dim, variant='Full', results=HERE/'Results', packed=False):
    """Return one TRACE model. Its edge_memory.gru slot contains the evolved cell."""
    model, cfg = load_model(Path(ref), dim)
    path = Path(results) / variant / f'D{dim}' / 'edge.json'
    cell = EdgeCell.load(path, dim, checkpoint(Path(ref), dim))
    if packed:
        from FastCell import freeze
        cell = freeze(cell)
    model.edge_memory = replace_gru(model.edge_memory, cell)
    if model.edge_memory.gru is not cell or any(
        isinstance(m, (torch.nn.GRU, torch.nn.GRUCell)) for m in model.modules()
    ):
        raise RuntimeError('Failed to replace the internal edge GRU')
    model._find_edges = MethodType(near, model)
    return model.eval(), cfg


@torch.no_grad()
def replay(ref, data, out, dim=3, variant='Full', results=HERE/'Results', packed=False):
    model, cfg = load_trace_examm(ref, dim, variant, results, packed)
    case = PLAN[dim]['audit'][0]
    n_steps = {2: 64, 3: 32}[dim]
    x = position(data, 'valid', dim, case)
    pos = torch.tensor(x[1])
    vel = torch.tensor(x[1] - x[0])
    types = torch.zeros(len(pos), dtype=torch.long)
    radius = pos.new_full((len(pos),), cfg['radius'])
    edges = []
    def record_step(module, args, value):
        edges.append(len(value))

    handle = model.edge_memory.gru.register_forward_hook(record_step)
    try:
        trajectory = model.rollout(pos, vel, types, radius, n_steps=n_steps, dt=cfg['dt'],
                                   box_size=cfg['box_size'], contact_projection=True)
    finally:
        handle.remove()
    y = torch.stack([s['pos'] for s in trajectory]).numpy()
    if len(edges) != n_steps or not np.isfinite(y).all():
        raise RuntimeError('Incomplete EXAMM forecast')
    diff = y.astype(np.float64) - x[2:2+n_steps].astype(np.float64)
    errors = np.sqrt(np.square(diff).sum(axis=2).mean(axis=1))
    report = dict(packed=packed, model='TRACE + EXAMM-15', variant=variant, dim=dim, case=case,
                  particles=len(pos), forecasts=n_steps, gru_modules=0, examm_calls=len(edges),
                  edge_updates=sum(edges), future_rmse=float(errors.mean()), final_rmse=float(errors[-1]))
    out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(out/'forecast.npz', positions=np.concatenate([x[1:2], y]),
                        edges=edges, rmse=errors, radius=cfg['radius'], box=cfg['box_size'])
    (out/'run.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf8', newline='\n')
    print(json.dumps(report))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('ref', 'data', 'out'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--results', type=Path, default=HERE/'Results')
    parser.add_argument('--dim', type=int, choices=[2,3], default=3)
    variants = ['Full', 'Distilled', 'Motion', 'Pruned/Width12', 'Pruned/Width8', 'Pruned/Width4', 'Sweep']
    parser.add_argument('--variant', choices=variants, default='Full')
    parser.add_argument('--packed', action='store_true', help='Prepack recurrent weights for CPU inference')
    torch.set_num_threads(2)
    replay(**vars(parser.parse_args()))
