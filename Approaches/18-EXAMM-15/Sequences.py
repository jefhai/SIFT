"""Reconstruct labeled GRU histories only once, independently of evolution."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from Pairs import load_model, position, sample

# Fixed assignments. Evolution and its early stopping only see the train split.
PLAN = {
    2: dict(fit=[4, 6, 9, 16], select=[8, 14], audit=[8, 3]),
    3: dict(fit=[11, 12, 17, 18], select=[16, 3], audit=[5, 4]),
}


def checkpoint(ref, d):
    return hashlib.sha256((ref / f'checkpoints/sand{d}d/trace_{d}d_final.pt').read_bytes()).hexdigest()


@torch.no_grad()
def collect(model, cfg, pos, count, seed):
    raw = sample(model, cfg, pos, count, seed)
    attr, latent, context, key = [torch.from_numpy(raw[k]) for k in ('attr', 'latent', 'context', 'key')]
    assert len(torch.unique(key, dim=0)) == len(key) == count
    assert (key[:, 0] < key[:, 1]).all() and key[:, 2].min() >= 1
    assert key[:, 2].max() + 31 < len(pos)
    assert torch.allclose(model.edge_encoder(attr.flatten(0, 1)).view_as(latent), latent, atol=2e-5)
    u = torch.cat((latent, context), -1)
    mem = model.edge_memory
    birth = mem.initialize(attr[:, 0])
    state, labels = birth, []
    for step in u.unbind(1):
        state = mem.gru(step, state)
        labels.append(state)
    teacher = torch.stack(labels, 1)
    assert u.shape == (count, 32, 256) and teacher.shape == (count, 32, 16)
    assert all(t.isfinite().all() for t in (u, birth, teacher))
    return dict(u=u.numpy(), birth=birth.numpy(), teacher=teacher.numpy(), key=key.numpy())


def build(ref, data, out, d, count):
    model, cfg = load_model(ref, d)
    digest = checkpoint(ref, d)
    records = []
    for role, cases in PLAN[d].items():
        split = 'valid' if role == 'audit' else 'train'
        for case in cases:
            name = f'{role}-D{d}-{case:03d}'
            folder = out / name
            path = folder / 'edges.npz'
            seed = 150000 + 1000*d + 100*(split == 'valid') + case
            p = position(data, split, d, case)
            src = data / split / f'D{d}-{case}.bin'
            spec = dict(scene=name, split=split, checkpoint=digest, seed=seed, tracks=count,
                        source=hashlib.sha256(src.read_bytes()).hexdigest())
            meta = folder / 'source.json'
            if not meta.exists():
                folder.mkdir(parents=True, exist_ok=True)
                a = collect(model, cfg, p, count, seed)
                np.savez(path, **a)
                spec.update(births_after_first=int((a['key'][:, 2] > 1).sum()),
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest())
                meta.write_text(json.dumps(spec, indent=2)+'\n')
            rec = json.loads(meta.read_text())
            if not (spec.items() <= rec.items() and rec['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()):
                raise ValueError(f'Incompatible cached data in {folder}')
            records.append(rec)
    (out / f'index-{d}.json').write_text(json.dumps(records, indent=2)+'\n')
    print(d, len(records)*count, 'tracks,', sum(r['births_after_first'] for r in records), 'later births')


def read(out, d, role):
    records = json.loads((out / f'index-{d}.json').read_text())
    chunks = []
    for case in PLAN[d][role]:
        name = f'{role}-D{d}-{case:03d}'
        r, = [item for item in records if item['scene'] == name]
        path = out / name / 'edges.npz'
        if r['sha256'] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(f'Corrupt cached data in {name}')
        with np.load(path, allow_pickle=False) as f:
            chunks.append({k: torch.from_numpy(f[k]) for k in ('u','birth','teacher')})
    return {k: torch.cat([c[k] for c in chunks]) for k in chunks[0]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('ref', 'data', 'out'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--count', type=int, default=128)
    args = parser.parse_args()
    torch.set_num_threads(2)
    for d in PLAN:
        build(args.ref, args.data, args.out, d, args.count)
