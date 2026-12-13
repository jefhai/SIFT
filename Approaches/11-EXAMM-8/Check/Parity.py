"""Replay ordered validation windows in the deployed WARP shader and CPU PyTorch."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
os.environ['CUDA_VISIBLE_DEVICES'] = ''
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'
import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "Train"))
from Model import Motion
from Emit import emit

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate(condition, message):
    if not condition:
        raise RuntimeError(message)

def recurrent_state(model, rows):
    """Expose the hidden activations omitted from Motion.forward's return tuple."""
    batch, steps = rows.shape[:2]
    n = model.n
    prev = rows.new_zeros(batch, n)
    states = []
    W = model.w * model.mask
    for step in range(steps):
        now = rows.new_zeros(batch, n)
        now[:,model.inputs] = torch.tanh(rows[:,step,:20] + model.bias[model.inputs])
        for layer in model.layers:
            now[:,layer] = torch.tanh(torch.nn.functional.linear(
                torch.cat([now,prev], 1), W[layer], model.bias[layer]))
        states.append(now[:,model.state])
        prev = now
    return torch.stack(states, 1)

def evaluate(args):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    model = Motion()
    model.load_state_dict(torch.load(args.checkpoint, weights_only=True, map_location='cpu'))
    model.eval()
    generated = emit(model.export())
    shader = ROOT / "Motion.hlsl"
    validate(generated == shader.read_text(encoding='utf8'),
             "Checkpoint and Motion.hlsl differ. Supply the checkpoint used for the current export.")
    hashes = {name: digest(path) for name,path in [
        ("checkpoint",args.checkpoint), ("Motion.hlsl",shader), ("Features.h",ROOT/"Features.h"),
        ("Model.py",ROOT/"Train"/"Model.py"), ("Parity.hlsl",HERE/"Parity.hlsl"),
        ("Parity.cpp",HERE/"Parity.cpp"), ("Parity.py",HERE/"Parity.py")]}
    windows, files = [], []
    for f in sorted(args.samples.glob('*-valid.npz')):
        with np.load(f,allow_pickle=False) as data:
            rows = data['rows']
        validate(rows.ndim == 3 and rows.shape[1:] == (8,47), f"Bad sequence shape in {f.name}")
        validate(len(rows) >= 512, f"Need at least 512 complete sequences in {f.name}")
        idx = np.linspace(0,len(rows)-1,512,dtype=int)
        files.append(dict(source=f.name, available=len(rows), windows=len(idx), sha256=digest(f)))
        windows.append(rows[idx,:,:44])
    validate(len(files) == 2, "Expected both held-out validation simulations")
    x = np.ascontiguousarray(np.concatenate(windows),dtype='<f4')
    validate(np.isfinite(x).all(), "Nonfinite input")
    x.tofile(work/'rows.bin')
    exe = work/'Parity.exe'
    subprocess.run([args.compiler, HERE/'Parity.cpp', '-std=c++20', '-O2', '-static',
                    '-Wl,--threads=1', '-ld3d11', '-ld3dcompiler_47','-o',exe],check=True)
    subprocess.run([exe,HERE/'Parity.hlsl',work/'rows.bin',work/'output.bin'],check=True)
    validate(hashes['Motion.hlsl']==digest(shader), "Motion shader changed during execution")
    warp = np.fromfile(work/'output.bin',dtype='<f4').reshape(len(x),8,8)
    validate(np.isfinite(warp).all() and (warp[:,:,3] == 1).all(),"Incomplete shader output")
    with torch.inference_mode():
        inputs = torch.from_numpy(x)
        raw, logit = model(inputs)
        reference = torch.where(logit.unsqueeze(-1)>0,raw,0.).numpy()
        state = recurrent_state(model,inputs).numpy()
        reset, reset_logit = model(inputs,reset=True)
        cold = torch.where(reset_logit.unsqueeze(-1)>0,reset,0.).numpy()
    delta = np.abs(warp[:,:,:3].astype(np.float64)-reference)
    history = np.abs(warp[:,:,4:4+len(model.state)]-state)
    different = np.any(warp[:,:,:3]!=0,axis=-1) != np.any(reference!=0,axis=-1)
    active = int(np.any(reference!=0,axis=-1).sum())
    metrics = dict(device='D3D11 WARP', torch=str(torch.__version__), files=files, hashes=hashes,
                   selection_sha256=digest(work/'rows.bin'), windows=len(x), steps=len(x)*8,
                   predicted_nonzero=active, zero_mask_mismatches=int(different.sum()),
                   max_abs_mm=float(delta.max()), rmse_mm=float(np.sqrt((delta*delta).mean())),
                   max_state_error=float(history.max()), reset_max_abs_mm=float(np.abs(cold-reference).max()))
    metrics['passed'] = bool(metrics['max_abs_mm'] <= 0.0001 and metrics['max_state_error'] <= 0.00002
                             and not different.any() and 0 < active < metrics['steps'])
    (work/'parity.json').write_text(json.dumps(metrics,indent=2)+'\n',encoding='utf8')
    print(json.dumps(metrics,indent=2))
    validate(metrics['passed'], "WARP and PyTorch failed the parity check")
    if args.report:
        report = f"""# EXAMM - 8 · Tuned motion parity

**Passed** on {metrics['windows']:,} complete windows and {metrics['steps']:,} predictions. The CPU PyTorch checkpoint and the deployed Direct3D 11 shader on WARP agreed on all moving and zero-displacement decisions. PyTorch emitted {active:,} nonzero predictions.

| Check | Measured | Limit |
|---|---:|---:|
| Maximum absolute axis error in mm | {metrics['max_abs_mm']:.6g} | 0.0001 |
| Root mean square axis error in mm | {metrics['rmse_mm']:.6g} | Descriptive |
| Maximum absolute recurrent state error | {metrics['max_state_error']:.6g} | 0.00002 |
| Zero versus nonzero disagreements | {metrics['zero_mask_mismatches']} | 0 |

[Parity.py](Parity.py) samples 512 evenly spaced window indices including both endpoints from each of {files[0]['source']} and {files[1]['source']}. It reads only the 20 input features and eight 3D basis vectors from each timestep. Each sample preserves eight-step chronology. The GPU test harness uses the **software rasterizer WARP** and never requests a hardware adapter.

[Parity.hlsl](Parity.hlsl) includes the original feature declaration and deployed network. Each thread starts with zero recurrent state and carries it through the eight steps in float32. The script applies the same strict positive logit threshold to PyTorch displacement. It also replays the masked layer weights to expose the carried history values. The source regenerated from the checkpoint must match Motion.hlsl before the shader runs. Forcing a reset every step in PyTorch changed at least one component by {metrics['reset_max_abs_mm']:.6g} mm.

This check measures implementation agreement on fixed observations. It excludes feature construction, neighbour search, physical accuracy, closed-loop integration and hardware performance.

## Reproduce

Use x64 LLVM-MinGW clang++, Python with NumPy and PyTorch, the corresponding checkpoint and the validation samples. From the Sift root run

```powershell
python -B Approaches/11-EXAMM-8/Check/Parity.py --samples Checks/Examm8/Samples --checkpoint Checks/Examm8/{args.checkpoint.parent.name}/best.pt --work Checks/Examm8/Parity --compiler clang++.exe
```

The work folder receives the executable, binary probes and parity.json with the full hashes and results. The measured PyTorch version was {torch.__version__}.

| Input | SHA-256 |
|---|---|
| {args.checkpoint.parent.name}/best.pt | `{hashes['checkpoint']}` |
| Motion.hlsl | `{hashes['Motion.hlsl']}` |
| Selected float32 inputs | `{metrics['selection_sha256']}` |
"""
        args.report.write_text(report,encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkpoint',type=Path,required=True)
    p.add_argument('--samples',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--compiler',default='clang++.exe')
    p.add_argument('--report',type=Path,help="Optional path for a Markdown summary after success")
    evaluate(p.parse_args())
