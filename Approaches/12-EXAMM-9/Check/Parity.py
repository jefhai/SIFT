"""Validate the frozen motion and scalar edge exports on CPU and D3D11 WARP."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
os.environ.update(CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                  OPENBLAS_NUM_THREADS="1")
import numpy as np
import torch

here = Path(__file__).resolve().parent
root = here.parent
sys.path.insert(0, str(root / "Train"))
from Model import Motion
from Export import emit, edges


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selected(folder, edge):
    # Sample equal counts from every validation case. Do not use target columns.
    rows = np.memmap(folder/"valid.bin", "<f4", mode="r").reshape(100, 224, 32, 47)
    with (folder/"valid-windows.csv").open(newline="") as fp:
        labels = list(csv.DictReader(fp))
    require(len(labels) == 22400, "Unexpected number of windows")
    for i, row in enumerate(labels):
        name = row["folder"]
        require(int(row["index"]) == i and name.endswith("-valid") and
                int(name[:4]) == 801+i//224, "Validation ordering mismatch")
    offsets = np.linspace(0, 223, 16, dtype=int)
    x = np.empty((1600, 32, 46), dtype="<f4")
    x[:, :, :44] = rows[:, offsets, :, :44].reshape(1600, 32, 44)
    for kind, bounds in enumerate([(0, 2), (-4, 4)]):
        vals = np.linspace(*bounds, len(x)*32, dtype="f4")
        centers = np.asarray(edge["centers"][kind], dtype="f4")
        # Probe one float on both sides of each knot as well as the exact knot.
        vals[1:10] = np.concatenate((centers, np.nextafter(centers, np.float32(-np.inf)),
                                     np.nextafter(centers, np.float32(np.inf))))
        x[:, :, 44+kind] = vals.reshape(len(x), 32)
    require(np.isfinite(x).all(), "Nonfinite input")
    return x


@torch.inference_mode()
def reference(x, graph, edge):
    # Use the original training implementations. Only the positive weight
    # parametrization changes because the JSON already stores post-softplus gains.
    from Graph import Exchange
    torch.set_num_threads(1)
    class FrozenExchange(Exchange):
        def gains(self):
            return self.weights
    model = Motion(root/"Train/motion.json").eval()
    for layer, data in zip(model.head[::2], graph["decoder"]):
        layer.weight.copy_(torch.tensor(data["w"]))
        layer.bias.copy_(torch.tensor(data["b"]))
    require(emit(model.export()) == emit(graph), "Incomplete frozen motion import")
    inputs = torch.from_numpy(x)
    y, logits, _ = model(inputs)
    motion = torch.where(logits[..., None] > 0, y, 0)
    cold, cold_logits, _ = model(inputs, reset=True)
    reset = torch.where(cold_logits[..., None] > 0, cold, 0)
    history = torch.zeros(len(x), 32, 4)
    prev = None
    for t in range(32):
        _, _, prev = model.core(inputs[:,t:t+1,:20], prev=prev)
        history[:, t, :prev.shape[-1]] = prev
    radial = FrozenExchange().eval()
    radial.centers.copy_(torch.tensor(edge["centers"]))
    radial.weights.copy_(torch.tensor(edge["weights"]))
    pair, wall = inputs[...,44], inputs[...,45]
    ones = torch.ones_like(pair)
    result = torch.stack([radial.messages(pair, ones, 0), radial.messages(wall, ones, 1),
                          ones*edge["band"], 1/(1+edge["band"]*(8*pair))], -1)
    return motion.numpy(), history.numpy(), result.numpy(), float((motion-reset).abs().max())


def run(args):
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    source = root/"Train"
    graph = json.loads((source/"motion.json").read_text())
    edge = json.loads((source/"edge.json").read_text())
    require(emit(graph) == (root/"Motion.hlsl").read_text(), "Motion export mismatch")
    require(edges(edge) == (root/"Edge.hlsl").read_text(), "Edge export mismatch")
    files = [source/f for f in ("motion.json","edge.json","Model.py","Emit.py","Graph.py","Export.py")]
    files += [root/f for f in ("Motion.hlsl","Edge.hlsl","Features.h")]
    files += [here/f for f in ("Parity.cpp","Parity.hlsl","Parity.py")]
    hashes = {p.name:digest(p) for p in files}
    x = selected(args.samples, edge)
    x.tofile(work/"rows.bin")
    exe = work/"Parity.exe"
    subprocess.run([args.compiler, here/"Parity.cpp", "-std=c++20", "-O2", "-static",
                    "-Wl,--threads=1", "-ld3d11", "-ld3dcompiler_47", "-o", exe], check=True)
    subprocess.run([exe, here/"Parity.hlsl", work/"rows.bin", work/"output.bin"], check=True)
    warp = np.fromfile(work/"output.bin", "<f4").reshape(len(x),32,12)
    require(np.isfinite(warp).all() and (warp[:,:,3]==1).all(), "Invalid shader response")
    ref, hist, radial, reset = reference(x, graph, edge)
    require(hashes == {p.name:digest(p) for p in files}, "Sources changed during replay")
    active = (ref != 0).any(-1)
    mismatch = int(np.count_nonzero(active != (warp[:,:,:3]!=0).any(-1)))
    diff = np.abs(warp[:,:,:3].astype("f8") - ref)
    state = np.abs(warp[:,:,4:8] - hist)
    edge_error = np.abs(warp[:,:,8:12] - radial)
    metrics = dict(device="D3D11 WARP", cpu="PyTorch "+str(torch.__version__),
                   windows=len(x), steps=len(x)*32, cases=100,
                   state_slots=len(graph["state"]), nonzero=int(active.sum()),
                   zero_mask_mismatches=mismatch, reset_max_change_mm=reset,
                   max_axis_mm=float(diff.max()), rmse_axis_mm=float(np.sqrt(np.mean(diff**2))),
                   max_history=float(state.max()), max_pair=float(edge_error[:,:,0].max()),
                   max_surface=float(edge_error[:,:,1].max()), max_band=float(edge_error[:,:,2].max()),
                   max_attenuation_factor=float(edge_error[:,:,3].max()))
    print(json.dumps(metrics, indent=2))
    passed = (metrics["max_axis_mm"]<=1e-4 and metrics["max_history"]<=2e-5 and
              edge_error.max()<=2e-6 and mismatch==0 and reset>0 and 0<active.sum()<active.size)
    metrics["passed"] = bool(passed)
    metrics["sha256"] = dict(hashes, probes=digest(work/"rows.bin"),
                             validation=digest(args.samples/"valid.bin"))
    report = json.dumps(metrics, indent=2)+"\n"
    (work/"parity.json").write_text(report)
    require(passed, "CPU/WARP parity check failed")
    if args.report:
        args.report.write_text(report, encoding="utf-8", newline="\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--compiler", default="clang++.exe")
    parser.add_argument("--report", type=Path)
    run(parser.parse_args())
