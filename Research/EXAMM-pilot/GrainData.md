# Full-population GPU recordings

Each trajectory uses **1,850,398 individual grains** from the standard [Grain solver](../../Approaches/02-Grain/README.md). [ExportGrain.cpp](ExportGrain.cpp) runs the same native D3D11 state and shader binaries as the simulator, without Unity rendering. It starts each trajectory from the shipped Bed.bin packing, whose generating shuffle uses seed 3931. The exporter never repacks the bed or recompiles the shaders.

## Running the exporter

From the Sift root with LLVM-MinGW clang++ on the path, run the following in PowerShell. Use a fresh output folder to preserve the original recordings. The exporter replaces same-named CSVs. Each execution prints timings and error metrics for the new data.

```powershell
New-Item -ItemType Directory -Force -Path Checks | Out-Null
clang++.exe -std=c++20 -O3 -Wall -static Research/EXAMM-pilot/ExportGrain.cpp -o Checks/ExportGrain.exe -ld3d11 -ld3dcompiler_47
./Checks/ExportGrain.exe Assets/StreamingAssets/Approaches/02-Grain Checks/grain-repeat
```

The separate verification.json manifest describes the **original** run, including the input, shader and CSV SHA-256 hashes and elapsed time for each trajectory. GPU atomics can change the order of operations, so repeat recordings may differ slightly. Preserve the original CSVs for model comparisons.

## What each row measures

Every 60 Hz row follows eight fixed 1/480 s solver steps. The recorder uses three staging buffers, checking the captured positions against the pose of their own frame even when read back later. Only aggregate observations are saved.

| Field | Measurement |
|---|---|
| `slats` | Number of bars in the basket. Clear width per gap is 109/(slats + 1) − 3 mm. |
| `height`, `forward` | World Y and Z of the basket floor centre in metres. X is 0.030 m and yaw is −0.15 rad throughout. |
| `pitch` | Rotation in radians about the scoop's X axis, positive when the lip dips. |
| `vertical_speed`, `forward_speed`, `tilt_speed` | Backward differences in m/s, m/s and rad/s. The first row has zero speeds. |
| `held` | Instantaneous **occupancy mass** in grams. Sum 1,600 × 1,000 × 4πr³/3 for every grain centre inside the basket envelope, with r in metres. |

The basket envelope in local coordinates spans −53 to +53 mm across, −64 to +64 mm along its length and 0 to 42 mm above its floor. The bounds are inclusive. It is a rectangular measuring region even where the sides taper. It may include buried bed material, grains passing through the region and grains above the tapered sides. It excludes any pile above 42 mm. **Occupancy cannot be interpreted directly as supported mass or discharge rate.** Current occupancy is available to the offline experiment. A live predictor using that feature would still need to measure or estimate it.

## Evaluation design

The scoop starts above the bed at 92 mm height, with pitch 0.22 rad. Every run begins with zero occupancy. It then lowers, sweeps, lifts, waits for drainage and tips back into the tray. The source specifies the individual timings, depths, travel distances and tilt angles. These are scripted trajectories, and some speeds exceed the interactive input limits.

Each 3.5 s trajectory contains 210 rows. Predict `held` at frame *t + 6* from observations through *t* for a 100 ms forecast. Apply the shift exactly once per file. This yields 204 pairs per sequence. Keep entire files together and reset recurrent state between them. Every validation and test feature range lies inside the corresponding training range. Fit any learned scaling on training data only.

| Split | CSV basenames | Pairs | Persistence MAE | Persistence RMSE |
|---|---|---:|---:|---:|
| Training | train05, train08, train11, train13, train16, train18, train21, train23 | 1,632 | 26.968 g | 59.380 g |
| Validation | valid09, valid15 | 408 | 26.211 g | 60.742 g |
| Test | test12, test19 | 408 | 28.819 g | 62.460 g |

Persistence uses the observation at *t* as the forecast at *t + 6*. Metrics pool the pairs within each split in physical units. Both test slat counts are held out. The test covers interpolation on one packing and one material under related motions. It cannot establish accuracy for independent initial beds, unconstrained manual scoop motion or physical litter.

## Integrity and timing

The Windows x64 export took **35.666 seconds** including GPU simulation, transfers, CPU checks and CSV output. That covers 42 s of simulated motion, 2,520 recorded frames and 20,160 solver steps. The recorder checked 4,663,002,960 particle records. All centres were finite and inside the export bounds. All per-index radii remained identical to the starting bed, preserving the calculated **8,357.80687684 g** throughout. This timing excludes rendering, training and inference.
