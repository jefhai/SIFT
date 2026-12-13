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
from Bed import emit_profile


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def coarse_signal(folder, labels, offsets, data):
    # The training feature array only contains the weighted mean. Reconstruct
    # the distinct 4 mm broad gate from all grains at the same observation.
    result = np.empty((100,len(offsets),32), np.float32)
    checksum = hashlib.sha256()
    for scene in range(100):
        selected_rows = [labels[scene*224+i] for i in offsets]
        source = folder/selected_rows[0]["folder"]/"particles.bin"
        raw = source.read_bytes()
        checksum.update(raw)
        p = np.frombuffer(raw, "<f4").reshape(97,144,4)[:96,:,:3]
        past = (p-p[np.maximum(np.arange(96)-1,0)])*1000
        speed = np.linalg.norm(past,axis=-1)
        start = np.array([int(r["start"]) for r in selected_rows])
        frame = start[:,None]+np.arange(32)
        grain = np.array([int(r["grain"]) for r in selected_rows])[:,None]
        own = data[scene*len(offsets):(scene+1)*len(offsets),:,20:23]
        require(np.array_equal(own,past[frame,grain]), "DEM history index mismatch")
        cell = np.floor(p/np.float32(.004)).astype(np.int32)
        # With fewer than 128 coordinates on each axis, no corner aliases
        # occur in the wrapped 128**3 addressing of BedContacts.hlsl.
        require((np.ptp(cell,axis=(0,1))<127).all(), "Possible wrapped corner alias")
        adjacent = np.abs(cell[frame]-cell[frame,grain][:,:,None,:]).max(-1)<=1
        result[scene] = np.where(adjacent, speed[frame], 0).max(-1)
    return result.reshape(-1,32), checksum.hexdigest()


def gate_probes(x, bed):
    # Isolate each gate input and straddle every strict comparison.
    gates = np.zeros((len(x)*32,3), np.float32)
    start = 0
    for axis, name in enumerate(["own","coarse","surface","receiver"]):
        c = np.float32(bed[name])
        gates[start:start+3,axis if axis<3 else 1] = [
            np.nextafter(c,np.float32(-np.inf)), c, np.nextafter(c,np.float32(np.inf))]
        start += 3
    rng = np.random.default_rng(23071)
    gates[start:] = rng.uniform(0,2,(len(gates)-start,3))*[
        bed["own"],max(bed["coarse"],bed["receiver"]),bed["surface"]]
    v = rng.normal(size=gates.shape)
    v /= np.linalg.norm(v,axis=1,keepdims=True)
    v *= np.geomspace(1e-5,1e4,len(v))[:,None]*bed["scale"]
    v[:3] = [[0,0,0],[bed["scale"],0,0],[0,-bed["scale"],0]]
    x[:,:,50:53] = gates.reshape(len(x),32,3)
    x[:,:,53:56] = v.reshape(len(x),32,3)


def selected(dem, mpm, kernels, bed, data_root):
    # Sample every validation scene. The three displacement targets are never read.
    rows = np.memmap(dem/"valid.bin", "<f4", mode="r").reshape(100, 224, 32, 47)
    with (dem/"valid-windows.csv").open(newline="") as fp:
        labels = list(csv.DictReader(fp))
    require(len(labels) == 22400, "Unexpected number of windows")
    for i, row in enumerate(labels):
        name = row["folder"]
        require(int(row["index"]) == i and name.endswith("-valid") and
                int(name[:4]) == 801+i//224, "Validation ordering mismatch")
    offsets = np.linspace(0, 223, 16, dtype=int)
    data = [rows[:, offsets, :, :44].reshape(1600, 32, 44)]
    scales = [np.ones(1600, np.float32)]
    material = np.memmap(mpm/"valid.bin", "<f4", mode="r").reshape(-1, 32, 47)
    units = np.fromfile(mpm/"valid.scale", "<f4")
    with (root/"MPM/index.csv").open(newline="") as f:
        records = [r for r in csv.DictReader(f) if r["split"]=="valid"]
    expected = 0
    for record in records:
        begin = int(record["first_window"])
        end = begin+int(record["windows"])
        require(begin==expected and (units[begin:end]==np.float32(record["length_mm"])).all(),
                "Wrong MPM row order or scale")
        ids = np.linspace(begin, end-1, 64, dtype=int)
        data.append(material[ids,:,:44])
        scales.append(units[ids])
        expected = end
    require(expected == len(units) == len(material), "MPM record length mismatch")
    x = np.zeros((sum(map(len,data)), 32, 56), "<f4")
    x[:,:,:44] = np.concatenate(data)
    x[:,:,48] = np.concatenate(scales)[:,None]
    signal, particle_hash = coarse_signal(data_root, labels, offsets, data[0])
    x[:len(signal),:,49] = signal
    gate_probes(x,bed)
    require(np.array_equal(np.unique(x[:,:,48]), np.array([1.,3.6,6.8], "<f4")), "Missing scale")
    for j, edge in enumerate(kernels):
        for kind, bounds in enumerate([(0, 2), (-4, 4)]):
            vals = np.linspace(*bounds, len(x)*32, dtype="f4")
            c = np.asarray(edge["centers"][kind], dtype="f4")
            vals[1:10] = np.concatenate((c, np.nextafter(c, np.float32(-np.inf)),
                                         np.nextafter(c, np.float32(np.inf))))
            x[:,:,44+2*j+kind] = vals.reshape(len(x), 32)
    require(np.isfinite(x).all(), "Nonfinite input")
    return x, len(records)+100, particle_hash


@torch.inference_mode()
def bed_reference(x, motion, folder, bed, warp):
    # Evaluate the exported bed thresholds in float32. Use an independent
    # double-precision expression for the smooth vector bound.
    def triggers(own, coarse, mean, surface):
        local = (own>np.float32(bed["own"])) | (surface>np.float32(bed["surface"]))
        return (local|(coarse>np.float32(bed["coarse"]))), (local|(mean>np.float32(bed["receiver"])))

    def limited(v):
        a = np.asarray(v,np.float64)
        ratio = np.linalg.norm(a,axis=-1,keepdims=True)/bed["scale"]
        return a*(1+ratio**4)**(-.25)

    def disagreements(packed, flags):
        require(np.isin(packed,[0.,1.,2.,3.]).all(), "Invalid decision bit mask")
        return [int(np.count_nonzero((packed.astype(int)&(1<<k)>0)!=ref))
                for k,ref in enumerate(flags)]

    probes = triggers(x[:,:,50],x[:,:,51],x[:,:,51],x[:,:,52])
    unit = disagreements(warp[:,:,23],probes)
    unit_head = np.abs(warp[:,:,20:23]-limited(x[:,:,53:56])).max()
    dem = x[:,0,48]==1
    rows = x[dem]
    out = warp[dem]
    own,mean,wall = (np.linalg.norm(rows[:,:,i:i+3],axis=-1) for i in (20,23,38))
    broad,local = triggers(own,rows[:,:,49],mean,wall)
    gates = disagreements(out[:,:,19],(broad,local))
    mask = broad & local
    # Parallel composition check. Both early exits must clear history.
    net = Motion(folder/"motion.json").eval()
    inputs = torch.from_numpy(rows)
    enabled = torch.from_numpy(mask)
    y, logit, _ = net(inputs,torch.ones(len(rows)),active=enabled)
    pred = limited(torch.where((enabled & (logit>0))[...,None],y,0).numpy())
    saved = np.zeros_like(out[:,:,28:32])
    prev = None
    for t in range(32):
        _,_,prev = net.core(inputs[:,t:t+1,:20],active=enabled[:,t:t+1],prev=prev)
        saved[:,t,:prev.shape[-1]] = prev.numpy()
    values = dict(steps=int(mask.size),active_bed=int(broad.sum()),active_receiver=int(local.sum()),
        composed_active=int(mask.sum()),inactive_after_active=int((mask[:,:-1]&~mask[:,1:]).sum()),
        active_bed_mismatches=gates[0],active_receiver_mismatches=gates[1],
        max_bed_head_mm=float(np.abs(out[:,:,16:19]-limited(motion[dem])).max()),
        max_composed_axis_mm=float(np.abs(out[:,:,24:27]-pred).max()),
        max_composed_history=float(np.abs(out[:,:,28:32]-saved).max()),
        probe_steps=int(x.shape[0]*32),probe_bed_mismatches=unit[0],probe_receiver_mismatches=unit[1],
        probe_max_head_mm=float(unit_head),width_mm=bed["scale"])
    values["passed"] = bool(not any(gates+unit) and values["inactive_after_active"]>0 and
        unit_head<=2e-6 and values["max_bed_head_mm"]<=1e-4 and
        values["max_composed_axis_mm"]<=1e-4 and values["max_composed_history"]<=2e-5 and
        (out[:,:,28:32][~mask]==0).all() and (out[:,:,24:27][~mask]==0).all())
    return values


@torch.inference_mode()
def reference(x, folder, graph, kernels, gate):
    torch.set_num_threads(1)
    model = Motion(folder/"motion.json").eval()
    require(emit(model.export()) == emit(graph), "Incomplete frozen motion import")
    inputs = torch.from_numpy(x)
    scale = inputs[:,0,48]
    y, logits, _ = model(inputs, scale)
    motion = torch.where(logits[..., None] > 0, y, 0)
    cold, cold_logits, _ = model(inputs, scale, reset=True)
    reset = torch.where(cold_logits[..., None] > 0, cold, 0)
    history = torch.zeros(len(x), 32, 4)
    prev = None
    for t in range(32):
        _, _, prev = model.core(inputs[:,t:t+1,:20], prev=prev)
        history[:, t, :prev.shape[-1]] = prev
    probes = []
    for j, data in enumerate(kernels):
        # edge.json contains the positive gains after the training softplus.
        centers = torch.tensor(data["centers"])
        weights = torch.tensor(data["weights"])
        pair = inputs[...,44+2*j]
        band = data["band"]
        for kind in (0,1):
            distance = inputs[...,44+2*j+kind:45+2*j+kind]
            probes.append((torch.relu(centers[kind]-distance)*weights[kind]).sum(-1))
        probes.extend([torch.full_like(pair,band), 1/(1+band*(8*pair))])
    prefilter = torch.stack([inputs[...,a:a+3].norm(dim=-1) for a in (20,23,38)],-1).amax(-1)>gate["cut"]
    impact = ((motion-reset).abs()*scale[:,None,None]).max().item()
    return motion.numpy(), history.numpy(), torch.stack(probes,-1).numpy(), prefilter.numpy(), impact


def run(args, arm, exe):
    work = args.work.resolve()/arm
    work.mkdir(parents=True, exist_ok=True)
    source = root/"Train"
    folder = source/arm
    graph = json.loads((folder/"motion.json").read_text())
    params = json.loads((folder/"edge.json").read_text())
    gate = json.loads((folder/"gate.json").read_text())
    bed = json.loads((folder/"bed.json").read_text())
    require(emit_profile(bed)==(folder/"Bed.hlsl").read_text(), "Bed export mismatch")
    kernels = [params.get(domain,params) for domain in ("litter","sand")]
    require(emit(graph)==(folder/"Motion.hlsl").read_text(), "Motion export mismatch")
    for data, file in zip(kernels, ("Edge.hlsl","SandEdge.hlsl")):
        require(edges(data)==(folder/file).read_text(), file+" export mismatch")
    files = [folder/f for f in ("motion.json","edge.json","gate.json","Motion.hlsl",
                                 "Edge.hlsl","SandEdge.hlsl","Gate.hlsl")]
    files += [folder/"Bed.hlsl",folder/"bed.json"]
    files += [source/f for f in ("Model.py","Emit.py","Export.py","Bed.py")]
    files += [here/f for f in ("Parity.cpp","Parity.hlsl","Parity.py")]
    files += [root/"Features.h",root/"MPM/index.csv"]
    hashes = {p.name:digest(p) for p in files}
    x, cases, particle_hash = selected(args.samples, args.mpm, kernels, bed, args.data or args.mpm.parent/"Data")
    x.tofile(work/"rows.bin")
    subprocess.run([exe, here/"Parity.hlsl", work/"rows.bin", work/"output.bin", arm], check=True)
    warp = np.fromfile(work/"output.bin", "<f4").reshape(len(x),32,32)
    require(np.isfinite(warp).all() and np.isin(warp[:,:,3],[1.,2.]).all(), "Invalid shader response")
    ref, hist, radial, prefilter, reset = reference(x, folder, graph, kernels, gate)
    require(hashes == {p.name:digest(p) for p in files}, "Sources changed during replay")
    active = (ref != 0).any(-1)
    mismatch = active != (warp[:,:,:3]!=0).any(-1)
    pre_mismatch = prefilter != (warp[:,:,3]==2.)
    encoded = np.abs(warp[:,:,:3].astype("f8") - ref)
    diff = encoded*x[:,:,48:49]
    state = np.abs(warp[:,:,4:8] - hist)
    edge_error = np.abs(warp[:,:,8:16] - radial)
    metrics = dict(arm=arm, device="D3D11 WARP", cpu="PyTorch "+str(torch.__version__),
                   windows=len(x), steps=len(x)*32, cases=cases,
                   state_slots=len(graph["state"]), nonzero=int(active.sum()),
                   zero_mask_mismatches=int(mismatch.sum()), prefilter_mismatches=int(pre_mismatch.sum()),
                   reset_max_change_mm=reset, max_axis_mm=float(diff.max()),
                   rmse_axis_mm=float(np.sqrt(np.mean(diff**2))), max_history=float(state.max()))
    metrics["bed"] = bed_reference(x, ref, folder, bed, warp)
    metrics["domains"] = {}
    for domain, unit in (("DEM",1.),("Sand-2D",3.6),("Sand-3D",6.8)):
        idx = x[:,0,48]==np.float32(unit)
        metrics["domains"][domain] = dict(steps=int(idx.sum()*32),max_axis_mm=float(diff[idx].max()),
            max_encoded=float(encoded[idx].max()),nonzero=int(active[idx].sum()),
            mask_mismatches=int(mismatch[idx].sum()),max_history=float(state[idx].max()))
    for j, domain in enumerate(("litter", "sand")):
        metrics[domain+"_edges"] = dict(zip(("pair","wall","band","attenuation_factor"),
                                   edge_error[:,:,4*j:4*j+4].max((0,1)).tolist()))
    passed = (metrics["max_axis_mm"]<=1e-4 and metrics["max_history"]<=2e-5 and
              edge_error.max()<=2e-6 and not mismatch.any() and not pre_mismatch.any() and
              reset>0 and 0<active.sum()<active.size and metrics["bed"]["passed"])
    metrics["passed"] = bool(passed)
    print(json.dumps(metrics,indent=2),flush=True)
    metrics["sha256"] = dict(hashes, probes=digest(work/"rows.bin"), validation_particles=particle_hash,
        dem=digest(args.samples/"valid.bin"),mpm=digest(args.mpm/"valid.bin"),scale=digest(args.mpm/"valid.scale"))
    report = json.dumps(metrics, indent=2)+"\n"
    (work/"parity.json").write_text(report)
    require(passed, "CPU/WARP parity check failed")
    if args.report:
        (args.report/("parity-"+arm+".json")).write_text(report, encoding="utf-8", newline="\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--mpm", type=Path, required=True)
    parser.add_argument("--data", type=Path, help="Raw validation scenes (default is Data next to MPM)")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--compiler", default="clang++.exe")
    parser.add_argument("--report", type=Path, help="Output directory")
    parser.add_argument("--arms", nargs="+", default=["DEM","MPM","Hybrid"])
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    exe = args.work.resolve()/"Parity.exe"
    subprocess.run([args.compiler, here/"Parity.cpp", "-std=c++20", "-O2", "-static",
                    "-Wl,--threads=1", "-ld3d11", "-ld3dcompiler_47", "-o", exe], check=True)
    for arm in args.arms:
        require(arm in ("DEM","MPM","Hybrid"), "Unknown arm")
        run(args, arm, exe)
