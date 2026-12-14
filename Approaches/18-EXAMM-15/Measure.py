"""Time each edge update on the exact same recorded TRACE graph features."""
import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import torch

from Edge import EdgeCell
from FastCell import freeze
from Pairs import load_model
from Sequences import read, checkpoint

VARIANTS = ['Pruned/Width12','Pruned/Width8','Pruned/Width4','Sweep']


@torch.no_grad()
def measure(ref,pairs,results,d):
    data = read(pairs,d,'audit')
    birth, inputs, target = data['birth'], data['u'], data['teacher']
    teacher, _ = load_model(ref,d)
    gru = teacher.edge_memory.gru
    u = inputs.flatten(0,1)
    h = torch.cat((birth[:,None], target[:,:-1]),1).flatten(0,1)
    calls = dict(GRU=lambda: gru(u,h))
    detail = {}
    for variant in VARIANTS:
        cell = EdgeCell.load(results/variant/f'D{d}'/'edge.json',d,checkpoint(ref,d))
        packed = freeze(cell)
        prev = cell.start(birth)
        state = packed.start(birth)
        histories, pred = [], []
        for x in inputs.unbind(1):
            histories.append(state)
            state, prev = packed(x,state), cell(x,prev)
            torch.testing.assert_close(state,prev,atol=0,rtol=0)
            torch.testing.assert_close(packed.read(state),cell.read(prev),atol=0,rtol=0)
            pred.append(packed.read(state))
        hx = torch.stack(histories,1).flatten(0,1)
        def invoke(net=packed,carry=hx):
            return net.read(net(u,carry))
        calls[variant] = invoke
        detail[variant] = dict(inputs=cell.P.shape[1], words=packed.width,
                               coefficients=sum(x.numel() for x in cell.parameters())+cell.encode.numel(),
                               hidden_rmse=float((torch.stack(pred,1)-target).square().mean().sqrt()))
    # Rotate the order. All timings include the recurrent computation and readout.
    keys = list(calls)
    times = {k:[] for k in keys}
    for i in range(50):
        offset = i%len(keys)
        for k in keys[offset:]+keys[:offset]:
            tic = perf_counter()
            y = calls[k]()
            duration = 1000*(perf_counter()-tic)
            assert y.isfinite().all() and y.shape == h.shape
            if i>=10:
                times[k].append(duration)
    return dict(dim=d,torch=torch.__version__,device='cpu',threads=torch.get_num_threads(),
                updates_per_call=len(u),packed_parity_max_abs=0,details=detail,
                median_ms={k:median(v) for k,v in times.items()},samples_ms=times)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('ref','pairs','results','dest'):
        cli.add_argument(name,type=Path)
    a = cli.parse_args()
    torch.set_num_threads(2)
    scores = [measure(a.ref,a.pairs,a.results,d) for d in (2,3)]
    a.dest.write_text(json.dumps(scores,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
