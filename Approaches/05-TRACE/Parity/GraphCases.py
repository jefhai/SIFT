"""Freeze a small all-active CPU replay of the complete trained pair graph."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

import torch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'Training'))
from Train import Trace, ROOT, N, dataset, sequence, topology

PACK, STEPS = 20, 8
MODES = ('GRU', 'EXAMM3')


@torch.no_grad()
def export(packs, dest):
    weights = json.loads((ROOT / 'weights.json').read_text())
    metrics = json.loads((ROOT / 'metrics.json').read_text())
    digest = hashlib.sha256(packs.read_bytes()).hexdigest()
    assert all(metrics[k]['data_sha256'] == digest for k in MODES)
    assert N == 80 and PACK % 2 == 0  # Even packs use 480 Hz.
    frames = sequence(dataset(packs), [PACK])[:STEPS]
    stats = topology(frames)
    nets = {}
    for key in MODES:
        model = Trace(key)
        model.load_state_dict({k: torch.tensor(v, dtype=torch.float32)
                               for k, v in weights[key].items()}, strict=True)
        nets[key] = model.eval()

    data = bytearray(struct.pack('<8sII', b'SIFTG001', N, STEPS))

    def floats(x):
        assert torch.isfinite(x).all()
        data.extend(x.contiguous().numpy().astype('<f4', copy=False).tobytes())

    prior, seen = set(), set()
    memory = {key: None for key in MODES}
    departures = 0
    for frame in frames:
        keys = frame.ids.tolist()
        active = set(keys)
        assert keys == sorted(active)
        counts = (len(keys), len(active & prior), len(prior - active), len((active & seen) - prior))
        departures += counts[2]
        data.extend(struct.pack('<4I', *counts))
        p, v, r = frame.state.reshape(N, 7).split([3, 3, 1], -1)
        floats(torch.cat((p, r), -1))
        floats(torch.cat((v, torch.zeros_like(r)), -1))
        data.extend(struct.pack('<%dI' % len(keys), *keys))
        for key in MODES:
            a, memory[key] = nets[key](frame, memory[key], audit=True)
            next_v = v + (1. / 480.) * a
            assert next_v.norm(dim=1).max() < 1.24  # No speed limiting in this fixture.
            floats(a)
            floats(next_v)
            floats(p + (1. / 480.) * next_v)
            floats(memory[key])
        seen.update(active)
        prior = active
    assert stats['retained'] and stats['recontacts'] and departures
    print('pack', PACK, 'frames', STEPS, 'undirected', stats, 'departures', departures)
    print('bytes', len(data), 'sha256', hashlib.sha256(data).hexdigest())
    dest.write_bytes(data)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('packs', type=Path, help='Original packs.bin from Generate.cpp')
    cli.add_argument('destination', type=Path)
    args = cli.parse_args()
    export(args.packs, args.destination)
