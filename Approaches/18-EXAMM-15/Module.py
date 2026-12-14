"""Differentiable EXAMM tanh cell with 1–12 feature and 8 or 16 carry inputs.

Run python Module.py path/to/winner.json to replay its adjacent native parity.bin.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F


class _Level(nn.Module):
    """Gather just the enabled edges into a dense matrix for a single GEMM."""

    def __init__(self, rows, columns, edges):
        super().__init__()
        # Index 0 is a constant zero. Missing edges cannot receive Adam updates.
        indices = [[edges.get((src, dst), 0) for src in columns] for dst in rows]
        self.register_buffer("indices", torch.tensor(indices, dtype=torch.long))
        self.register_buffer("rows", torch.tensor(rows, dtype=torch.long))

    def forward(self, z, weights, bias):
        return F.linear(z, weights[self.indices], bias[self.rows])


class Cell(nn.Module):
    """One tick. State columns follow graph['state'], including delayed inputs."""

    def __init__(self, graph, *, dtype=None):
        super().__init__()
        width, rank = graph["inputs"], graph["outputs"]
        if rank not in (8, 16) or not 1 <= width - rank <= 12 or graph["activation"] != "tanh":
            raise ValueError("Expected 1–12 projected features and 8 or 16 carry inputs")
        self.graph = deepcopy(graph)
        self.state = list(graph["state"])
        nodes, edges = graph["nodes"], graph["edges"]
        n = len(nodes)
        if self.state != sorted({e["src"] for e in edges if e["lag"]}) or not 1 <= len(self.state) <= 3:
            raise ValueError("Expected one to three distinct, ordered delayed sources")

        def ordered(field, count):
            pairs = sorted((v[field], i) for i, v in enumerate(nodes) if v[field] >= 0)
            if [k for k, i in pairs] != list(range(count)):
                raise ValueError(f"Invalid {field} indices")
            return [i for k, i in pairs]

        inputs, outputs = ordered("input", width), ordered("output", rank)
        if dtype is None:
            dtype = torch.get_default_dtype()
        self.bias = nn.Parameter(torch.tensor([v["bias"] for v in nodes], dtype=dtype))
        self.weight = nn.Parameter(torch.tensor([e["weight"] for e in edges], dtype=dtype))
        incoming = [[] for _ in nodes]
        indices = {}
        for k, e in enumerate(edges, 1):
            src, dst, lag = e["src"], e["dst"], e["lag"]
            if not (0 <= src < n and 0 <= dst < n and (lag == 1 or lag == 0 and src < dst)):
                raise ValueError("Invalid source, destination or delay in EXAMM graph")
            if not lag:
                incoming[dst].append(src)
            key = (src + n * lag, dst)
            if key in indices:
                raise ValueError("Duplicate EXAMM edge")
            indices[key] = k

        # Delayed columns are read from the previous tick, even if their source
        # also appears as a current-tick column at an earlier depth.
        delayed = [n + i for i in self.state]
        if any(incoming[i] for i in inputs):
            raise ValueError("Unexpected feedforward edge into an input")
        self.register_buffer("inputs", torch.tensor(inputs, dtype=torch.long))
        self.input_feedback = (_Level(inputs, delayed, indices)
                               if any(e["dst"] in inputs for e in edges) else None)
        depths = [0] * n
        for i in range(n):
            if i not in inputs:
                depths[i] = 1 + max((depths[j] for j in incoming[i]), default=0)
        columns = inputs + delayed
        self.levels = nn.ModuleList()
        for depth in range(1, max(depths) + 1):
            rows = [i for i, d in enumerate(depths) if d == depth]
            self.levels.append(_Level(rows, columns, indices))
            columns.extend(rows)
        self.register_buffer("emit", torch.tensor([columns.index(i) for i in outputs]))
        self.register_buffer("keep", torch.tensor([columns.index(i) for i in self.state]))

    def forward(self, x, prev, mask=None):
        """Map x[B,features+rank] and prev[B,K] to predictions[B,rank] and state[B,K]."""
        weights = F.pad(self.weight, (1, 0))
        offset = (self.bias[self.inputs] if self.input_feedback is None
                  else self.input_feedback(prev, weights, self.bias))
        inputs = torch.tanh(x + offset)
        if mask is not None:  # Temporary scoring only, before structural removal.
            inputs = inputs * mask
        z = torch.cat((inputs, prev), dim=1)
        for level in self.levels:
            z = torch.cat((z, torch.tanh(level(z, weights, self.bias))), dim=1)
        return z.index_select(1, self.emit), z.index_select(1, self.keep)

    def to_graph(self):
        """Export current weights. Drop validation scores from the original fit."""
        result = deepcopy(self.graph)
        for node, bias in zip(result["nodes"], self.bias.detach().tolist()):
            node["bias"] = bias
        for edge, weight in zip(result["edges"], self.weight.detach().tolist()):
            edge["weight"] = weight
        for key in ("valid_mse", "reset_mse"):
            result.pop(key, None)
        return result


@torch.no_grad()
def check_parity(path):
    graph = json.loads(path.read_text())
    width = graph["inputs"]
    refs = torch.frombuffer(bytearray(path.with_name("parity.bin").read_bytes()),
                            dtype=torch.float32).reshape(16, graph["steps"], width + graph["outputs"])
    for dtype, tolerance in ((torch.float64, 1e-6), (torch.float32, 1e-5)):
        cell = Cell(graph, dtype=dtype)
        state = torch.zeros(len(refs), len(cell.state), dtype=dtype)
        predictions = []
        for tick in refs.to(dtype).unbind(1):
            output, state = cell(tick[:, :width], state)
            predictions.append(output)
        error = (torch.stack(predictions, 1) - refs[:, :, width:]).abs().max().item()
        if not error < tolerance:
            raise AssertionError(f"{dtype} native parity error {error} exceeds {tolerance}")
        print(dtype, "native max absolute error", error)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("winner", type=Path)
    check_parity(cli.parse_args().winner)
