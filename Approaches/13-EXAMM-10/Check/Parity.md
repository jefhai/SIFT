# Frozen model parity at 400 Hz

[PyTorch reference](Parity.py) · [D3D11 host](Parity.cpp) · [Shader replay](Parity.hlsl)

All three tuned exports passed on D3D11 WARP, the Windows software rasterizer. Each arm received the same 2,432 sequences of 32 steps. Within each sequence the recurrent state starts at zero and carries forward for all steps. Observations come from recorded validation trajectories. These results measure numerical agreement between implementations. They cannot establish physical accuracy, stability during rollout, or hardware performance.

| Frozen arm | Maximum axis error in mm | RMS axis error in mm | Maximum state error | Maximum change in mm after resetting memory |
|---|---:|---:|---:|---:|
| [DEM](../Results/parity-DEM.json) | 4.86 × 10⁻⁶ | 1.60 × 10⁻⁷ | 7.15 × 10⁻⁷ | 0.461 |
| [MPM](../Results/parity-MPM.json) | 8.58 × 10⁻⁷ | 2.46 × 10⁻⁸ | 7.45 × 10⁻⁷ | 0.176 |
| [Hybrid](../Results/parity-Hybrid.json) | 7.72 × 10⁻⁶ | 3.96 × 10⁻⁸ | 3.87 × 10⁻⁷ | 0.143 |

Every arm agreed on every activity decision and every separate prefilter decision. Pair and boundary messages, learned attenuation constants and attenuation factors matched exactly for both litter and Sand kernels. The history-reset control computes a maximum absolute component change within the same CPU model after clearing history each step. Its nonzero effect confirms that memory can influence the output. The check does not rank the physical merit of these changes.

## Coverage

- DEM contributes 16 evenly spaced windows from each of 100 validation simulations. Its 51,200 steps use 1 mm per encoded length unit.
- Sand contributes 64 evenly spaced windows per complete validation record in the [MPM index](../MPM/index.csv). There are 20,480 2D steps at 3.6 mm per unit and 6,144 3D steps at 6.8 mm per unit.
- Only the 44 observed features enter replay. The target displacement is excluded. The shader receives inverse scale. Error calculations convert output components back to mm using each window’s original scale.
- PyTorch loads the frozen graph and decoder with [Motion](../Train/Model.py). Each software compute lane runs the corresponding arm’s generated motion shader. The prefilter is tested independently so every motion path and saved activation remains observable, even on rows that the production prefilter would skip.
- Independent scalar probes sweep pair distances from 0 to 2 and signed boundary distances from −4 to 4. Both profiles include all three learned breakpoints, their adjacent float32 values, and the common scaling factor at eight times the pair probe. The reference uses saved positive weights directly. Spatial neighbourhood assembly and full message rounds have separate trajectory tests.

Pass limits are 0.0001 mm absolute per displacement axis, 0.00002 per state scalar, 0.000002 per edge result, and zero prefilter or movement-mask disagreements. The reference must produce both active and quiet outputs, and resetting history must change at least one output. Reports store the source, data, and replay-input hashes.

## Full-bed deployment profile

The `bed` section of each report checks the three additional units exported by [Bed.py](../Train/Bed.py). These checks run alongside the standard motion, prefilter and scalar edge comparisons above. Each one uses the same 51,200 DEM validation steps. The separate Sand replay keeps its original head.

- **activeBed** receives own travel, a coarse neighbourhood maximum and nearest wall travel. Python reconstructs the maximum from all 144 observed grain histories in the validation scene. The maximum covers the current 4 mm cell and the 26 adjacent cells that share at least one corner with it. The check verifies that the wrapped grid has no aliases within each small validation scene, then passes the reconstructed scalar to the shader.
- **activeReceiver** uses the magnitude of the weighted neighbourhood travel already present in the feature tensor. The CPU independently tests both gates using the saved float32 cutoffs. Each gate is evaluated even when the other would reject a row.
- **bedHead** acts on the motion vector in physical millimetres at unit scale. The reference uses double precision to compute `v / (1 + (|v| / width)^4)^(1/4)`. Each report includes the active width, maximum axis discrepancy on the standard motion outputs and an isolated test of the bound.

In addition, 77,824 deterministic unit probes per arm include exact gate thresholds and adjacent float values on each side. Vector probes span zero through 10,000 widths in varied directions. They exercise the exported functions independently of the trained motion core. The isolated head tolerance is 0.000002 mm. Gates must agree on all validation and probe inputs.

A second recurrent path applies the conjunction of the two gates at every validation step. It clears state and outputs zero displacement whenever either gate rejects the proposal. The test checks those zeros exactly, requires at least one active-to-inactive transition and compares every carried activation and bounded displacement to PyTorch at the tolerances above. All three arms passed. This comparison isolates the exported decision and motion units. The GPU corner-index construction, subsequent edge passes and feedback through simulated particle positions require separate full-bed checks.

## Reproduction

Use Python with NumPy and CPU PyTorch on Windows, LLVM-MinGW clang++ and D3DCompiler 47. After generating both validation sets and retaining the raw DEM validation scenes, run these commands from the Sift root. The optional `--arms` argument accepts DEM, MPM and Hybrid. The report folder must exist. Re-run after exporting any change to the bed profiles.

```powershell
$e = 'Approaches/13-EXAMM-10'
$run = 'Checks/Examm10'
python -B "$e/Check/Parity.py" --compiler clang++.exe --work "$run/Parity" --samples "$run/Evolution/Samples" --mpm "$run/MPM" --data "$run/Data" --report "$e/Results"
```
