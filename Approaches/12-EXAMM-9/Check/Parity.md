# EXAMM - 9 export parity

**Passed** across 1,600 ordered windows from all 100 validation cases. CPU PyTorch and the deployed shader on Direct3D 11 WARP agreed on every zero versus nonzero motion decision. Of 51,200 predictions, 27,422 were nonzero. The [result file](../Results/parity.json) records all measurements and SHA-256 hashes.

| Check | Measured | Limit |
| --- | ---: | ---: |
| Largest absolute displacement error on one axis | 0.000002861 mm | 0.0001 mm |
| RMS displacement error across axes | 0.000000189 mm | Descriptive |
| Largest absolute history error | 0.000003941 | 0.00002 |
| Motion mask disagreements | 0 | 0 |
| Largest pair and surface scalar errors | 0 | 0.000002 |
| Largest attenuation coefficient and factor errors | 0 | 0.000002 |

[Parity.py](Parity.py) loads [motion.json](../Train/motion.json) and [edge.json](../Train/edge.json) directly. It verifies that regenerating both shaders matches the deployed text before invoking [Parity.cpp](Parity.cpp). The host explicitly requests the WARP software device. [Parity.hlsl](Parity.hlsl) includes the deployed motion and edge functions. All computations use float32.

Each of the 100 cases supplies 16 evenly spaced indices from its 224 validation windows. Only the 20 features and eight three-component vectors enter the motion head. Each sequence begins with zero memory and carries three recurrent values through 32 chronological observations. The CPU runs the [training model](../Train/Model.py) with the frozen decoder weights, then exposes history one step at a time. Resetting state on every step changed one predicted axis by as much as 0.661 mm, confirming sensitivity to history.

Each prediction also carries independent scalar probes of the [radial layers](../Train/Graph.py). Pair distance divided by summed radii spans 0 to 2. Signed surface distance divided by grain radius spans −4 to 4. The probes include each learned hinge and the adjacent float32 values on both sides. The exported weights already include softplus. The CPU uses those gains directly at unit scale. A separate test checks the attenuation factor at aggregate weights from 0 to 16.

This verifies implementation agreement on fixed inputs. It excludes spatial search, feature construction, the preliminary activity gate, graph reduction order, closed-loop trajectories, physical accuracy and hardware timing.

## Reproduce

Use the [validation samples](../Evolution/README.md), LLVM MinGW, Python, NumPy and CPU PyTorch. From the Sift root run

```powershell
$src = 'Approaches/12-EXAMM-9'
python -B "$src/Check/Parity.py" --samples Checks/Examm9/Evolution/Samples --work Checks/Examm9/Parity --compiler clang++.exe --report "$src/Results/parity.json"
```

The work directory receives the WARP executable, input and output binaries and a JSON record. The reported run used PyTorch 2.15.0+cpu.
