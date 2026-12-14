"""A local replacement for the GRU of a released TRACE spatial memory module."""
from copy import deepcopy
import json
from pathlib import Path
from types import MethodType

import torch
from torch import nn
from Module import Cell


def projection(x, rank):
    # Fit once on training sequences. Normalize principal axes for the tanh core.
    a = x.reshape(-1, x.shape[-1]).double()
    mean = a.mean(0)
    a = a - mean
    vals, axes = torch.linalg.eigh(a.T @ a / len(a))
    basis = axes[:, -rank:].flip(1)
    scale = vals[-rank:].flip(0).clamp_min(1.e-8).sqrt() / .22
    return mean.float(), (basis / scale).float(), (basis * scale).float()


@torch.no_grad()
def fit_maps(gru, batch, rank=8):
    # Preserve the edge directions that actually excite the teacher's gates.
    # Fold W_ih into the projection. No GRU gates are evaluated by the student.
    w = gru.weight_ih.detach()
    center, axes, _ = projection(batch['u'] @ w.T, 12)
    mu, encode, decode = projection(batch['teacher'], rank)
    return dict(P=w.T @ axes, b=-(center @ axes), mu=mu, encode=encode, decode=decode)


class EdgeCell(nn.Module):
    def __init__(self, graph, maps):
        super().__init__()
        self.core = Cell(graph)
        self.rank = graph['outputs']
        self.width = self.rank + len(self.core.state)
        self.P = nn.Parameter(maps['P'].contiguous().clone())
        self.b = nn.Parameter(maps['b'].contiguous().clone())
        self.mu = nn.Parameter(maps['mu'].contiguous().clone())
        self.decode = nn.Parameter(maps['decode'].contiguous().clone())
        self.register_buffer('encode', maps['encode'].contiguous().clone())

    def start(self, birth):
        m = (birth - self.mu) @ self.encode
        return torch.cat((m, m.new_zeros((len(m), self.width - self.rank))), 1)

    def read(self, carry):
        return carry[:, :self.rank] @ self.decode.T + self.mu

    def tick(self, features, prev):
        code, delayed = self.core(torch.cat((features, prev[:, :self.rank]), 1), prev[:, self.rank:])
        return torch.cat((code, delayed), 1)

    def forward(self, u, hx):
        return self.tick(u @ self.P + self.b, hx)

    def sequence(self, u, birth):
        # Only birth is teacher initialized. No teacher feedback at later steps.
        carry = self.start(birth)
        result = []
        for f in (u @ self.P + self.b).unbind(1):
            carry = self.tick(f, carry)
            result.append(self.read(carry))
        return torch.stack(result, 1)

    def export(self, path, dim, digest):
        maps = {k: getattr(self, k).detach().tolist() for k in ('P', 'b', 'mu', 'encode', 'decode')}
        data = dict(version=1, dim=dim, checkpoint=digest, graph=self.core.to_graph(), maps=maps)
        Path(path).write_text(json.dumps(data, allow_nan=False, separators=(',', ':')) + '\n')

    @classmethod
    def load(cls, path, dim, digest):
        bundle = json.loads(Path(path).read_text())
        if (bundle['version'], bundle['dim'], bundle['checkpoint']) != (1, dim, digest):
            raise ValueError("Cell and TRACE checkpoint do not match")
        return cls(bundle['graph'], {k: torch.tensor(v) for k, v in bundle['maps'].items()}).eval()


def _initialize(self, attr):
    return self.gru.start(self.birth_init(attr))


def _current(self, carry):
    return self.gru.read(carry)


def replace_gru(original, student):
    """Keep upstream update(), _spatial(), learned birth MLP and 16-wide readout ABI."""
    if original.gru.input_size != 256 or original.gru.hidden_size != 16 or original.heads != 1:
        raise ValueError("Expected the released 256-to-16 spatiotemporal GRU")
    result = deepcopy(original)
    result.gru = student
    result.carry_dim = student.width
    result.initialize = MethodType(_initialize, result)
    result.current = MethodType(_current, result)
    return result.eval()
