"""Replay the original two-branch fixture with constant gravity only for EXAMM3.

From the Sift root with the CPU training environment, use
    python -B Approaches/06-EXAMM-3/Parity/GraphCases.py Checks/TRACE-Training/packs.bin --check
Omit --check to regenerate the local GraphCases.bin. An optional second path
selects a different file. No training, GPU or edits to the archived scene are needed.

The original generator supplies recorded inputs at every frame and propagates
only edge memories. The new graph uses constant gravity plus the learned internal
force divided by mass and a bounded vertical response to load. Velocity and
position follow the same 480 Hz integration.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import importlib.util
from pathlib import Path
import struct

import numpy as np
import torch

HERE = Path(__file__).resolve().parent
TRACE = HERE.parents[1] / '05-TRACE'
ARCHIVE = TRACE / 'Parity' / 'GraphCases.bin'
spec = importlib.util.spec_from_file_location('original_cases', ARCHIVE.with_suffix('.py'))
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)


class GravityCases(original.Trace):
    def __init__(self, mode):
        super().__init__(mode)
        if mode == 'EXAMM3':
            self.external.register_forward_hook(self.gravity)

    def gravity(self, _inputs_module, _inputs, output):
        # Archive.forward scales this by 10 before adding the pair forces.
        self.response = 10. * output
        return output.new_tensor([0., -9.80665 / 10., 0.]).expand_as(output)

    def forward(self, f, *args, **kwargs):
        acc, memory = super().forward(f, *args, **kwargs)
        if self.mode != 'EXAMM3':
            return acc, memory
        # Run both message blocks with empty neighbourhoods.
        h = self.node(f.node)
        for block, scale in zip(self.next, self.scale):
            y = block(torch.cat([h, torch.zeros_like(h)], -1))
            h = h + scale * y * torch.rsqrt(y.square().mean(-1, keepdim=True) + 1e-5)
        # Call forward directly to bypass the module's gravity hook.
        empty = 10. * self.external.forward(h)
        p = f.state.reshape(-1, 7)
        i, j = f.ends, f.peers
        dy = p[i, 1] - p[j, 1]
        rr = p[i, 6] + p[j, 6]
        touching = (p[i, :3] - p[j, :3]).square().sum(-1) < rr.square()
        loaded = torch.zeros(len(p), dtype=torch.bool)
        loaded[i[touching & (dy > .18 * rr)]] = True
        extra = (self.response[:, 1] - empty[:, 1]).clamp_min(0.)
        support = torch.minimum(extra, (-acc[:, 1]).clamp(0., 9.80665)) * loaded
        assert torch.all(support <= 9.80665) and torch.all(support[~loaded] == 0.)
        assert torch.all((acc[:, 1] + support)[support > 0.] <= 0.)
        acc[:, 1] += support
        return acc, memory


def verify(data):
    baseline = ARCHIVE.read_bytes()
    if len(baseline) != len(data) or data[:16] != baseline[:16]:
        raise ValueError('Changed fixture layout')
    magic, n, steps = struct.unpack_from('<8sII', data)
    if (magic, n, steps) != (b'SIFTG001', 80, 8):
        raise ValueError('Unexpected graph fixture')
    offset = 16
    checked = 0
    changed = 0
    for f in range(steps):
        edges, = struct.unpack_from('<I', baseline, offset)
        # Counts, positions, velocity, edge IDs, then the complete TRACE block.
        start = offset + 16 + n*32 + edges*4 + n*36 + edges*16
        memory = start + n*36
        end = memory + edges*16
        if data[offset:start] != baseline[offset:start] or data[memory:end] != baseline[memory:end]:
            raise ValueError(f'Changed TRACE data or EXAMM3 memory in frame {f}')
        checked += start-offset + end-memory
        # No applied horizontal force. Vertical support is at most the weight.
        radius = np.frombuffer(data, '<f4', n*4, offset+16).reshape(n,4)[:,3].astype(np.float64)
        mass = radius**3 * (1600. * 4. * np.pi / 3.)
        a = np.frombuffer(data, '<f4', n*3, start).reshape(n,3)
        old = np.frombuffer(baseline, '<f4', n*3, start).reshape(n,3)
        count = int(np.any(a != old,axis=1).sum())
        residual = (mass[:,None] * (a - np.array([0., -9.80665, 0.]))).sum(axis=0)
        if (count == 0 or np.max(np.abs(residual[[0, 2]])) >= 1e-8
                or not -1e-8 <= residual[1] <= mass.sum()*9.80665 + 1e-8):
            raise ValueError(f'Gravity correction or internal balance failed at frame {f}')
        changed += count
        offset = end
    if offset != len(data):
        raise ValueError('Unexpected trailing data')
    print('Unchanged bytes including header, both memories and TRACE:', checked+16,
          'EXAMM3 acceleration vectors changed:', changed)


class Fixture:
    def write_bytes(self, data):
        verify(data)
        self.data = bytes(data)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('packs',type=Path)
    parser.add_argument('destination',type=Path,nargs='?',default=HERE / 'GraphCases.bin')
    parser.add_argument('--check',action='store_true',help='Require identical output without writing')
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Do not disable generator assertions')
    target = args.destination.resolve()
    if target.is_relative_to(TRACE.resolve()):
        raise ValueError('The archived fixture must remain unchanged')
    original.Trace = GravityCases
    result = Fixture()
    original.export(args.packs, result)
    if args.check:
        if result.data != target.read_bytes():
            raise ValueError('Regenerated bytes differ from '+str(target))
        print('PASS exact fixture reproduction')
    else:
        target.write_bytes(result.data)


if __name__ == '__main__':
    main()
