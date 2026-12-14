"""Separate the readout bottleneck from recurrent error on identical held-out histories."""
import argparse
import json
from pathlib import Path

import torch
from Edge import EdgeCell
from Sequences import checkpoint, read


def rmse(x):
    return float(x.square().mean().sqrt())


@torch.no_grad()
def diagnose(batch, cell):
    u, birth, truth = batch['u'], batch['birth'], batch['teacher']
    # The decoder is affine. Least squares finds the best possible code for each
    # target independently, even granting free access to true future memories.
    inv = torch.linalg.pinv(cell.decode.double().T).float()
    oracle = (truth - cell.mu) @ inv
    residual = oracle @ cell.decode.T + cell.mu - truth
    predicted = cell.sequence(u, birth)
    err = predicted - truth
    # Feed previous oracle *code*, retaining the evolved cell's delayed states.
    # This intervention is diagnostic only and cannot be used during prediction.
    carry = cell.start(birth)
    forced = []
    for step, code in zip(u.unbind(1), oracle.unbind(1)):
        carry = cell(step, carry)
        forced.append(cell.read(carry))
        carry = torch.cat([code, carry[:, cell.rank:]], 1)
    forced = torch.stack(forced, 1)
    assert rmse(residual) <= rmse(err) + 1.e-6
    return dict(rank=int(torch.linalg.matrix_rank(cell.decode)), hidden_rmse=rmse(err),
                oracle_readout_rmse=rmse(residual), oracle_feedback_rmse=rmse(forced-truth),
                irreducible_mse_fraction=float(residual.square().sum()/err.square().sum()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('ref', 'pairs', 'run', 'motion', 'out'):
        p.add_argument(name, type=Path)
    p.add_argument('--wide', type=Path)
    a = p.parse_args()
    torch.set_num_threads(2)
    results = {}
    for d in (2,3):
        batch = read(a.pairs, d, 'audit')
        results[d] = {}
        for label, root in [('distilled',a.run), ('calibrated',a.motion), ('full',a.wide)]:
            if root is None:
                continue
            cell = EdgeCell.load(root / f'D{d}/edge.json', d, checkpoint(a.ref, d))
            results[d][label] = diagnose(batch, cell)
    a.out.write_text(json.dumps(results, indent=2, allow_nan=False)+'\n')
