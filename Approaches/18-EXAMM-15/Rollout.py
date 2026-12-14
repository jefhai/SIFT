"""Paired CPU forecasts on a validation scene, after selection.

One warmup per variant. Time only the rollout and stacking its predicted
positions. Report mean per-frame particle RMSE in dataset coordinates.
"""
from time import perf_counter
from types import MethodType

import numpy as np
import torch

from Pairs import load_model, near, position


@torch.no_grad()
def compare(ref, data, dim, case, steps, replacement, reset=False):
    if dim not in (2, 3) or case < 1 or not 1 <= steps <= 300:
        raise ValueError("Expected a 2D or 3D validation scene and 1–300 predictions")
    x = position(data, "valid", dim, case)
    if x.shape != (302, len(x[0]), dim) or not np.isfinite(x).all():
        raise ValueError("Invalid Sand validation positions")
    model, cfg = load_model(ref, dim)
    if not (cfg["constrained_rollout"] and cfg["dt"] == 1. and model.vel_from_displacement):
        raise ValueError("Unexpected TRACE rollout configuration")
    model.eval()
    model._find_edges = MethodType(near, model)
    original = model.edge_memory
    forward = model.forward
    p = torch.tensor(x[1], dtype=torch.float32)
    velocity = torch.tensor(x[1] - x[0], dtype=torch.float32)
    radius = p.new_full((len(p),), cfg["radius"])
    types = torch.zeros(len(p), dtype=torch.long)
    truth = x[2:steps+2].astype(np.float64)
    result = dict(dim=dim, case=case, steps=steps, particles=len(p), threads=torch.get_num_threads())

    def forecast(n):
        # Upstream rollout initializes an empty contact history on each call.
        frames = model.rollout(p, velocity, types, radius, n_steps=n, dt=cfg["dt"],
                               box_size=cfg["box_size"], contact_projection=True)
        return torch.stack([f["pos"] for f in frames]).numpy()

    def measure(name):
        forecast(1)
        start = perf_counter()
        y = forecast(steps)
        ms = 1000 * (perf_counter() - start) / steps
        if y.shape != truth.shape or not np.isfinite(y).all() or not ms > 0:
            raise ValueError(f"Invalid {name} forecast or timing")
        errors = np.sqrt(np.square(y - truth).sum(axis=2).mean(axis=1))
        result[name] = dict(rmse=float(errors.sum() / (steps + 1)),  # Known seed contributes zero.
                            future_rmse=float(errors.mean()), final_rmse=float(errors[-1]),
                            ms_per_frame=ms)
        result[name]["speedup_vs_trace"] = result["trace"]["ms_per_frame"] / ms

    def reset_forward(*args, **kwargs):
        # Same intervention as Trace_NoMemory in the released code.
        kwargs.update(edge_memory_state=None, edge_id_map=None)
        return forward(*args, **kwargs)

    try:
        measure("trace")
        model.edge_memory = replacement.cpu().eval()
        measure("examm15")
        if reset:
            model.edge_memory = original
            model.forward = reset_forward
            measure("reset")
    finally:
        model.edge_memory = original
        model.forward = forward
    return result
