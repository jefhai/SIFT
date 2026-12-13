# EXAMM - 8 · Tuned motion parity

**Passed** on 1,024 complete windows and 8,192 predictions. The CPU PyTorch checkpoint and the deployed Direct3D 11 shader on WARP agreed on all moving and zero-displacement decisions. PyTorch emitted 5,776 nonzero predictions.

| Check | Measured | Limit |
|---|---:|---:|
| Maximum absolute axis error in mm | 2.38419e-06 | 0.0001 |
| Root mean square axis error in mm | 2.37798e-07 | Descriptive |
| Maximum absolute recurrent state error | 4.17233e-07 | 0.00002 |
| Zero versus nonzero disagreements | 0 | 0 |

[Parity.py](Parity.py) samples 512 evenly spaced window indices including both endpoints from each of 007-CrossPush-valid.npz and 008-PivotSlats-valid.npz. It reads only the 20 input features and eight 3D basis vectors from each timestep. Each sample preserves eight-step chronology. The GPU test harness uses the **software rasterizer WARP** and never requests a hardware adapter.

[Parity.hlsl](Parity.hlsl) includes the original feature declaration and deployed network. Each thread starts with zero recurrent state and carries it through the eight steps in float32. The script applies the same strict positive logit threshold to PyTorch displacement. It also replays the masked layer weights to expose the carried history values. The source regenerated from the checkpoint must match Motion.hlsl before the shader runs. Forcing a reset every step in PyTorch changed at least one component by 0.0507107 mm.

This check measures implementation agreement on fixed observations. It excludes feature construction, neighbour search, physical accuracy, closed-loop integration and hardware performance.

## Reproduce

Use x64 LLVM-MinGW clang++, Python with NumPy and PyTorch, the corresponding checkpoint and the validation samples. From the Sift root run

```powershell
python -B Approaches/11-EXAMM-8/Check/Parity.py --samples Checks/Examm8/Samples --checkpoint Checks/Examm8/Constraints/best.pt --work Checks/Examm8/Parity --compiler clang++.exe
```

The work folder receives the executable, binary probes and parity.json with the full hashes and results. The measured PyTorch version was 2.15.0+cpu.

| Input | SHA-256 |
|---|---|
| Constraints/best.pt | `c7515c5b2f6d3f424983e277e7015568926f9c8ec6eb0a3b9946d8e43556b594` |
| Motion.hlsl | `9c6cff22797d0706f4a6b20662477dac57d2f627fddd558cad2083c5925309d0` |
| Selected float32 inputs | `a85e2413d404c97284bbb55363519c4b5f43964ac62ac04acbe1f745c58ed565` |
