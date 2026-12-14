"""Prepack trained EXAMM cells for CPU inference. Run this file to check parity."""
from pathlib import Path
import json

import torch
from torch import nn
from torch.nn import functional as F


class _Packed(nn.Module):
    """Materialize a level's static sparse-to-dense mapping just once."""

    def __init__(self, level, weights, bias):
        super().__init__()
        self.register_buffer("weight", weights[level.indices.cpu()])
        self.register_buffer("bias", bias[level.rows.cpu()])


def _slices(indices, boundary):
    # Before the last level, z holds inputs, previous delays and hidden
    # activations. Its last level is a separate tensor. Collapse consecutive
    # requested columns into views, preserving emit order and repeated delays.
    spans = []
    for col in indices:
        last = col >= boundary
        start = col - boundary if last else col
        if spans and spans[-1][0] == last and spans[-1][1].stop == start:
            start = spans.pop()[1].start
        spans.append((last, slice(start, col + 1 - boundary if last else col + 1)))
    return tuple(spans)


class _FrozenCell(nn.Module):
    def __init__(self, student):
        super().__init__()
        self.width, self.rank = student.width, student.rank
        for name in ("P", "b", "mu", "encode", "decode"):
            value = getattr(student, name).detach()
            self.register_buffer(name, value.to(device="cpu", copy=True).contiguous())

        core = student.core
        weights = F.pad(core.weight.detach().cpu(), (1, 0))
        bias = core.bias.detach().cpu()
        self.feedback = None
        if core.input_feedback is None:
            self.register_buffer("offset", bias[core.inputs.cpu()])
        else:
            self.feedback = _Packed(core.input_feedback, weights, bias)
        levels = [_Packed(level, weights, bias) for level in core.levels]
        self.hidden = nn.ModuleList(levels[:-1])
        self.final = levels[-1]
        self.emit = _slices(core.emit.tolist() + core.keep.tolist(), self.final.weight.shape[1])

    @torch.no_grad()
    def start(self, birth):
        code = (birth - self.mu) @ self.encode
        return F.pad(code, (0, self.width - self.rank))

    @torch.no_grad()
    def read(self, carry):
        return (carry[:, :self.rank] @ self.decode.T).add_(self.mu)

    @torch.no_grad()
    def forward(self, u, hx):
        prev = hx[:, self.rank:]
        # Preserve the two separate additions and the contiguous tanh input.
        # Folding biases or changing the GEMM shape can change recurrent rounding.
        features = (u @ self.P).add_(self.b)
        x = torch.cat((features, hx[:, :self.rank]), 1)
        offset = (self.offset if self.feedback is None else
                  F.linear(prev, self.feedback.weight, self.feedback.bias))
        z = torch.cat((x.add_(offset).tanh_(), prev), 1)
        for level in self.hidden:
            new = F.linear(z, level.weight, level.bias).tanh_()
            z = torch.cat((z, new), 1)
        last = F.linear(z, self.final.weight, self.final.bias).tanh_()
        # No full final activation copy and no runtime column gathers.
        return torch.cat([(last if final else z)[:, span] for final, span in self.emit], 1)


def freeze(student):
    """Return a detached, independent CPU module with the EdgeCell inference API."""
    return _FrozenCell(student).eval()


@torch.no_grad()
def _check(path):
    from Edge import EdgeCell

    bundle = json.loads(path.read_text())
    student = EdgeCell.load(path, bundle["dim"], bundle["checkpoint"])
    packed = freeze(student)
    rng = torch.Generator().manual_seed(1500)
    birth = torch.randn(73, len(student.mu), generator=rng)
    u = torch.randn(73, 32, len(student.P), generator=rng)
    a, b = student.start(birth), packed.start(birth)
    torch.testing.assert_close(a, b, rtol=0, atol=0)
    for tick in u.unbind(1):
        a, b = student(tick, a), packed(tick, b)
        torch.testing.assert_close(a, b, rtol=0, atol=0)
        torch.testing.assert_close(student.read(a), packed.read(b), rtol=0, atol=0)
    print(path.parent.parent.name, path.parent.name, "32 steps, exact carry and readout")


if __name__ == "__main__":
    torch.set_num_threads(2)
    for variant in ("Full", "Distilled"):
        for d in (2, 3):
            _check(Path(__file__).parent / "Results" / variant / f"D{d}" / "edge.json")
