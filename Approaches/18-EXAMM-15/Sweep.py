"""Exhaustive projected-input pruning with brief retraining of a fixed shortlist."""
import argparse
import csv
import json
from pathlib import Path

import torch
from torch.nn import functional as F

from Edge import EdgeCell
from Pairs import load_model
from Prune import prune, required
from Sequences import checkpoint, read
from TrainPruned import metrics, recover, response


@torch.no_grad()
def shrink(cell, keep):
    graph = prune(cell.core.to_graph(), keep)
    return EdgeCell(graph, dict(P=cell.P[:, keep], b=cell.b[keep], mu=cell.mu,
                                encode=cell.encode, decode=cell.decode))


@torch.no_grad()
def screen(cell, fit, decoder, scale):
    # Same 32 fit tracks for every mask, eight per source. Never use audit data.
    batch = {k: v[::16] for k,v in fit.items()}
    x = batch['u'] @ cell.P + cell.b
    n, t, width = x.shape
    protected = required(cell.core.graph)
    choices = [bits for bits in range(1, 1<<width) if all((bits>>j)&1 for j in protected)]
    rows = []
    for offset in range(0, len(choices), 16):
        bits = choices[offset:offset+16]
        count = len(bits)
        mask = torch.tensor([[(b>>j)&1 for j in range(width)] for b in bits],dtype=x.dtype)
        mask = F.pad(mask,(0,cell.rank),value=1).repeat_interleave(n,0)
        state = cell.start(batch['birth']).repeat(count,1)
        hist = []
        for inp in x.unbind(1):
            inputs = torch.cat((inp.repeat(count,1),state[:,:cell.rank]),1)
            pred, delayed = cell.core(inputs, state[:,cell.rank:], mask)
            state = torch.cat((pred, delayed),1)
            hist.append(cell.read(state))
        output = torch.stack(hist,1)
        sq = (output.view(count,n,t,-1)-batch['teacher']).square().mean(-1)
        mem = .5*sq.mean((1,2))+.25*sq[:,:,:4].mean((1,2))+.25*sq[:,:,-8:].mean((1,2))
        pred = response(decoder,output,batch['u'].repeat(count,1,1)).view(count,n,t,-1)
        delta = (pred-batch['forces']) / scale
        penalty = F.smooth_l1_loss(delta,torch.zeros_like(delta),reduction='none').mean((1,2,3))
        for b, value in zip(bits,(mem+.20*penalty).tolist()):
            rows.append((value,b,[i for i in range(width) if (b>>i)&1]))
    # Validate temporary masks against physically rebuilt graphs at every width.
    for size in sorted(set(len(row[2]) for row in rows)):
        value, _, keep = min(row for row in rows if len(row[2]) == size)
        measured = metrics(shrink(cell,keep),batch,decoder,scale)[0]
        if abs(value-measured)>2.e-5:
            raise AssertionError((keep,value,measured))
    return sorted(rows)


def run(ref, pairs, trained, out, dim):
    folder = out / f'D{dim}'
    folder.mkdir(parents=True, exist_ok=False)
    model, _ = load_model(ref, dim)
    model.requires_grad_(False)
    decoder = model.force_decoder
    fit, select = [read(pairs,dim,role) for role in ('fit','select')]
    for group in (fit,select):
        group['forces'] = response(decoder, group['teacher'], group['u'])
    scale = fit['forces'].std(dim=(0,1)).clamp_min(1.e-8)
    digest = checkpoint(ref,dim)
    cell = EdgeCell.load(trained/'Width12'/f'D{dim}'/'edge.json',dim,digest)
    rows = screen(cell,fit,decoder,scale)
    with (folder/'masks.csv').open('x',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['mask_integer','width','fit_objective'])
        for value,b,keep in rows:
            writer.writerow([b,len(keep),value])
    candidates = []
    best = float('inf')
    seed = 15300 + dim
    for width in (4,6,8):
        for value,b,keep in [row for row in rows if len(row[2])==width][:2]:
            trial = shrink(cell,keep)
            torch.manual_seed(seed)  # Matched training batches across candidates.
            curve = recover(trial,160,fit,select,decoder,scale)
            score = metrics(trial,select,decoder,scale)[0]
            candidates.append(dict(mask=b,kept=keep,curve=curve,selection=score))
            if score < best:
                best, winner, mask = score, trial, b
    torch.manual_seed(seed+100)
    final = recover(winner,600,fit,select,decoder,scale)
    winner.export(folder/'edge.json',dim,digest)
    restored = EdgeCell.load(folder/'edge.json',dim,digest)
    check = metrics(restored,select,decoder,scale)
    assert check[0] == min(r[1] for r in final)
    log = dict(dim=dim, source='Pruned/Width12', protected=required(cell.core.graph), examined=len(rows),
               candidates=candidates, winner=mask, refinement=final, selection=check,
               coefficients=sum(p.numel() for p in restored.parameters())+restored.encode.numel())
    (folder/'sweep.json').write_text(json.dumps(log,indent=2,allow_nan=False)+'\n',encoding='utf8',newline='\n')
    print(dim,len(rows),mask,check[0],flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('ref','pairs','trained','out'):
        cli.add_argument(name,type=Path)
    args = cli.parse_args()
    torch.set_num_threads(2)
    for d in (2,3):
        run(args.ref,args.pairs,args.trained,args.out,d)
