# EXAMM‑16 full-bed friction check

## D3D11 contact parity

[Parity.hlsl](Parity.hlsl) includes the production [applyFriction](../Friction.hlsl) and [generated network](../Train/FrictionNet.hlsl) directly. [parity.py](parity.py) regenerates 165 wall and 165 pair test histories, each 48 samples long at 400 Hz. It reconstructs the physical gap from the contact pressure feature and both radii. Each pair uses both mass shares and independent four-channel histories. The forced pass supplies the teacher’s tangential and spin speeds at every step. The rollout pass feeds back the predicted speeds with the prescribed drive. Both passes retain the recurrent state. CPU PyTorch loads the frozen [weights](../Train/weights.json).

All 330 histories belong to the development test set. Their earlier results informed model refinement, so these histories cannot establish generalization. [Results by contact type](parity.csv) report differences against PyTorch on an NVIDIA GeForce RTX 5070 Ti using shader model 5.0. The final weight file SHA‑256 is `162c02beb84aec783641ea951b0d099e5c0bad55767d63b582e3a123d64aeb70`.

| Pass | Speed RMSE (mm/s) | Spin surface speed RMSE (mm/s) | Maximum integrated position difference (mm) | Maximum hidden component difference |
| --- | ---: | ---: | ---: | ---: |
| Forced | 0.00001290 | 0.00000912 | 0.00000127 | 0.00000045 |
| Rollout | 0.00007803 | 0.00007109 | 0.00003003 | 0.00000685 |

Both passed. The script rejects nonfinite outputs, speed errors above 0.1 mm/s, integrated position errors above 0.01 mm, state errors above 0.002 or off-axis motion above 0.000001 in shader units. This verifies the isolated tangential contact response with fixed contact identity. It does not measure physical accuracy, neighbour selection, sleep and wake, or the complete solver’s error.

From the Sift root with LLVM-MinGW, NumPy and CPU PyTorch available, run

~~~powershell
$bench = 'Approaches/19-EXAMM-16/Bench'
$out = 'Checks/Friction16/Parity'
New-Item -ItemType Directory -Force -Path $out | Out-Null
& clang++.exe -std=c++20 -O3 -static -municode '-Wl,--threads=1' "$bench/Parity.cpp" -ld3d11 -ld3dcompiler_47 -o "$out/Parity.exe"
if ($LASTEXITCODE) { throw 'Parity compilation failed' }
& python -B "$bench/parity.py" $out
~~~

## Full-bed replay

Run from the Sift project root after building both desktop DLLs. The host reuses EXAMM‑13’s [trial harness](../../16-EXAMM-13/Bench/Trial.cpp) and the original D3D11 hardware timer. It needs Windows, LLVM-MinGW and an empty result folder for each invocation.

~~~powershell
$bench = 'Approaches/19-EXAMM-16/Bench'
$out = 'Checks/Friction16'
$assets = 'Assets/StreamingAssets/Approaches'
New-Item -ItemType Directory -Force -Path $out | Out-Null
& clang++.exe -std=c++20 -O3 -static -municode '-Wl,--threads=1' "$bench/Friction.cpp" -ld3d11 -o "$out/Friction.exe"
if ($LASTEXITCODE) { throw 'Benchmark compilation failed' }
& "$out/Friction.exe" $assets "$out/Smoke" smoke
& "$out/Friction.exe" $assets "$out/Full" full
& "$out/Friction.exe" $assets "$out/Sweep" sweep
~~~

| Arm | Grain static μ | Grain sliding μ | Surface multiplier | Rolling |
| --- | ---: | ---: | ---: | ---: |
| default and replay | 0.56 | 0.448 | 0.68 | 0.02 |
| EXAMM‑13 | — | — | — | — |
| low | 0.30 | 0.15 | 0.40 | 0.002 |
| high | 0.90 | 0.81 | 1.25 | 0.10 |

The 12-frame smoke path presses and slides the scoop on the bed. Full mode uses the first 100 frames of the EXAMM‑13 stroke with 12 slats. After 12 stationary frames it shakes sideways for 36 frames, pauses for 18, tips for 41, lifts clear for 24 and holds for 36. Sweep mode adds four runs of that path. Each changes one value from default, in turn using 0.86 static, 0.24 sliding, 1.25 surface multiplier or 0.10 rolling. A surface multiplier may change multiple effective material properties.

## Interpretation

* Every run checks the initial 1,850,398 positions and radii against the same binary bed. Each command advances eight 480 Hz ticks and checks the accumulated 400 Hz sample count. The host checks every grain for finite positions and unchanged radius at every saved checkpoint. PASS covers these checks. Physical accuracy and friction sensitivity require separate evidence.
* `frames.csv` times the DLL command through the GPU output copy. Staging reads and CPU analysis occur after timing. `summary.csv` includes the cold first frame, mean and nearest-rank 95th percentile. These short fixed-order runs measure operation cost on this computer. Use interleaved repeats for performance claims.
* `checkpoints.csv` reports RMS displacement across matching IDs and counts of grains that moved more than 10 µm relative to the default run at the same frame. Compare low and high against replay at early contact before later trajectory divergence dominates. A change comparable to replay scatter is inconclusive. One replay cannot bound run-to-run variation.
* Elevated mass uses centres above 75 mm and density 1,600 kg/m³, including airborne particles. Floor and side leaks exceed 1 µm using the tray’s rounded profile. Deep pairs exceed 10% overlap relative to the sum of radii, counted once per pair across the bed at the end of the lift and shake. Blank fields indicate no measurement.

## Apparent deposit slope

`slopes.csv` and `radial.csv` use 5 mm cells with at least 20 grains below 160 mm centre height. The surface is the 99th percentile of grain top heights. A 3 × 3 median of the elevation above the initial bed locates the strongest deposit near the dump, inside x = 0–135 mm and z = 5–145 mm. The height cutoff excludes the raised scoop and may retain lower airborne grains.

At frame 267 the host fits a straight line to median surface height versus radial distance over 5 mm rings between 90% and 20% of the peak excess. It stops at the first ring below that range or with less than 65% angular coverage by cell count. The reported angle is the arctangent of the negative slope in degrees. For a resolved report the peak must be at least 4 mm, at least four rings must qualify, the fit must descend with R² ≥ 0.8 and the 90th percentile of absolute local surface changes over the final 200 ms must be ≤ 1 mm. Exclude all other statuses. This is a diagnostic on a confined, disturbed bed. A calibrated static angle of repose needs a dedicated experiment.
