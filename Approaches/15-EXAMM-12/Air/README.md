# Learning when a stack loses support

[Full-bed measurements](Results/Report.md) · [Release shader](Release.hlsl) · [Training inputs](index.csv) · [CPU fit](fit.json) · [Final edge replay](combined.json)

## Why the fifth grain lagged

In the [EXAMM - 11 cold-start experiment](../../14-EXAMM-11/Air/Results/Comparison.md), the bottom grain of a five-grain stack fell 49.049 mm over 100 ms. The top grain fell only 39.731 mm. The earlier [shader](../../14-EXAMM-11/Contacts.hlsl) used the same 0.176807 mm gap cutoff to infer a stationary link and to accept a message from a moving grain.

A short calculation explains the discontinuity. The first downward step of an isolated grain from the fitted [flight model](../../14-EXAMM-11/Train/Learned.hlsl) is 0.031029 mm. Apply the [earlier sender gain](../../14-EXAMM-11/Train/Arrival.hlsl) of 1.407456 at successive cold starts. Ignoring the two small edge exchanges, the first four launch distances are 0.0310, 0.0747, 0.1362 and **0.2227 mm**. The fourth exceeds the stationary gap cutoff. The fifth grain then receives no motion signal. Starting the learned flight model four samples late predicts 39.730722 mm of fall, consistent with the measured 39.730728 mm. This is a diagnostic for that geometry.

## A learned response to a disappearing link

The [EXAMM - 12 shader](../Contacts.hlsl) keeps the original support rule for stationary contacts. A moving neighbour on the free-group route contributes a separate signal. All distances and displacements in the release model are in mm at 400 Hz.

1. Reconstruct the previous relative position from the current separation plus the neighbour's last displacement minus the receiver's last displacement. Score absolute departure from touching and the upward component of this earlier direction. The two thresholds are calibrated from labelled links and decoys. Pool downward motion by positive link score. The confidence score has no probability calibration.
2. At the first prediction from rest, add the fitted multiple of pooled vertical displacement to the inherited learned flight prediction. The motion history stores the signal and its square, plus two exponentially decaying copies. Later predictions feed these four values into a linear readout. The fitted gain is 0.99 and the decay is 0.70. This lets motion catch up over several samples without sending the first step outside the local graph.
3. The host resets the four values when switching into or out of the free-group route. Shared motion and contact functions continue to handle other states. The model uses the same graph traversal, output buffer and two subsequent neural exchanges.

The 0.52 mm neighbourhood, vertical direction, free-group routing, prior-position reconstruction, choice of features and state dimensions are engineered. Sender admission is limited to downward launches within the fitted range, with half the first-step spacing as margin. No analytical acceleration, direct coordinate correction or hard penetration projection is applied by this head. The original free-flight coefficients remain frozen. The new coefficients come from supervised fitting without a topology search. The same parameters serve every grain.

## Training and test design

[Towers.cpp](Towers.cpp) calls the [independent double-precision DEM teacher](../../13-EXAMM-10/Data/Generate.cpp). Each of 120 simulations starts 144 spheres at rest and records 49 frames over 120 ms with 80 microsteps per interval. Radii range from 0.56 to 1.52 mm, density is 1,600 kg/m³ and initial column base heights span 105–340 mm. All examples remain clear of the floor. Each named [input folder](Inputs) includes a seed and specification. The corresponding scratch `trajectory.bin` contains a little-endian float32 array of shape `[49,144,4]` with x, y, z and radius in mm. The [index](index.csv) records every trajectory hash.

| Split | Input numbers | Simulations | Use |
|---|---|---:|---|
| Training | 0001–0048, 0073–0096 | 72 | Sender labels, gain and motion fit |
| Validation | 0049–0060, 0097–0108 | 24 | Diagnostic replays |
| Pilot | 0061–0072 | 12 | Development failure that prompted deeper training |
| Final test | 0109–0120 | 12 | Fresh seeds after extending the depth range |

Each sixth case supplies negative examples. These are tilted touching pairs with an upward normal component at most 0.84 or near-vertical pairs with a 0.075–0.45 mm gap. Positive examples are adjacent grains in upright touching columns. Fit each threshold halfway between the corresponding training extremes. This is a deliberately separable geometry task. The 1,213 positives and 144 decoys on the final test split produce zero geometry classification errors. That count excludes runtime scheduling and sender speed checks. Irregular piles and sliding contacts need separate evaluation.

[Fit.py](Fit.py) searches launch gains in 0.01 increments from 0.90 through 1.10 and decay in 0.05 increments from 0.30 through 0.90. Candidates must keep the initial transmitted step inside 0.50 mm for all fitted levels. For each of 130 admissible candidates, least squares fits four coefficients on 48-step trajectories. The loss sums squared position error and nine times squared interval-displacement error in mm. The fitting model assumes one newly activated level per step and omits exchanges. All points at a given level have the same predicted displacement. Averaging the teacher curves by level and weighting by the number of observations gives the same least-squares solution. Only complete columns enter the motion loss.

The [first fit](pilot.json) used training columns up to 12 grains. Its 100 ms validation error was 0.178 mm, yet the 14-grain development probe showed a large error at level 13. Those 12 simulations appear under `test` in the original pilot record and `pilot` in the final index. The same 72 original trajectories were retained. We added 48 simulations including columns through 18 grains and reserved fresh test cases. These are new seeds within the expanded design.

## CPU replay

The independent checks in [Verify.py](Verify.py) reproduce the pilot and the final fit. During replay, the predicted displacements determine the next neighbour gaps and arrivals. Each update includes two tied radial exchange layers. [fit.json](fit.json) holds the EXAMM - 10 DEM edges fixed across both motion models to isolate the change in release behaviour. [combined.json](combined.json) repeats the new prediction using the [EXAMM - 12 edge parameters](../Train/edge.json).

| Final test on 1,413 grains in complete columns | Old release | New release with same edges |
|---|---:|---:|
| Position RMSE at 50 ms | 4.955 mm | 0.568 mm |
| Position RMSE at 100 ms | 11.472 mm | 0.157 mm |
| Worst absolute error at 100 ms | 31.824 mm | 0.498 mm |
| Position RMSE over all 48 predictions | 7.850 mm | 0.735 mm |
| Interval velocity RMSE over all predictions | 0.122 m/s | 0.070 m/s |

With the updated edges, the new model scores 0.157 mm at 100 ms. Error remains larger early in long columns. The highest level of an 18-grain stack still lags by about 4.81 mm at 50 ms. Motion information must travel up the stack one level at a time. Beyond the fitted depths, the sender can leave the admissible range before the receiving grain starts moving.

These are vertical CPU replays of initially touching columns. They approximate free-group scheduling with a common periodic check, use adjacent pairs in their original order, and omit the dense decoder, tool, lateral movement, floating-point shader effects and arbitrary neighbour changes. They evaluate vertical free motion before impact. The hardware benchmark below provides a separate measurement.

## Full-bed protocol

[Check.cpp](Check.cpp) calls the packaged DLLs with all 1,850,398 original IDs. It verifies the 400 Hz sample counter, seed identity, radii and mass. No tool contact is possible during a cold release. A scratch copy relocates selected grains and preserves their IDs and radii.

- **Cold** repeats the [352-ID protocol](../../14-EXAMM-11/Air/README.md) at four heights with singles, horizontal rafts and five-grain columns. The comparison checks the identical positions and radii against archived EXAMM - 11 data.
- **Long** runs both DLLs on identical 804-ID configurations. Four repetitions at each of three base heights of 120, 210 and 380 mm give 12 columns per depth. Depths are 2, 5, 8, 12, 18 and 22. The final depth intentionally exceeds the training range. The trace encodes `replica = 10 × depth + row` and levels start at zero.
- **Withdrawal** uses the original 12-slat path and the 21-slat shake with lift. A detached grain lacks any contact path to the scoop, tray or a grounded grain at each graph observation within a 0.20 mm surface gap. A stationary ID stays within 50 µm of its initial position throughout each window. The comparison checks lift, the raised hold, and two seconds after fully withdrawing the tool.

The reporting script uses drag-free fall at 9.80665 m/s² only as a pre-impact evaluation reference. The CPU training curves instead come from the DEM trajectory files. The measurements cover specific fixtures and cannot certify all release geometries.

## Reproduction

Use x64 Windows, LLVM-MinGW clang++, Python with NumPy and a fresh scratch path. Commands below assume the Sift root. Training regenerates the input manifests, coefficient file and shader in this directory. The CPU verification compares hashes with the archived files when run before retraining. The shader check requires D3DCompiler 47 and creates no graphics device.

~~~powershell
$d = 'Approaches/15-EXAMM-12/Air'
$assets = 'Assets/StreamingAssets/Approaches'
$w = 'Checks/Examm12/Air'
New-Item -ItemType Directory -Force -Path $w | Out-Null
$w = (Resolve-Path $w).Path
clang++.exe -std=c++20 -O3 -march=native -ffp-contract=off -static "$d/Towers.cpp" -o "$w/Towers.exe"
& "$w/Towers.exe" "$w/Data"
python -B "$d/Verify.py" "$w/Data"
python -B "$d/Fit.py" "$w/Data"
python -B "$d/Verify.py" "$w/Data" --save
clang++.exe -std=c++20 -O3 -static "$d/Smoke.cpp" -ld3dcompiler_47 -o "$w/Smoke.exe"
Push-Location $d
try { & "$w/Smoke.exe" $w } finally { Pop-Location }
clang++.exe -std=c++20 -O3 -static -Wall -Wextra -municode '-Wl,--threads=1' "$d/Check.cpp" -ld3d11 -o "$w/Check.exe"
& "$w/Check.exe" $assets "$w/Run" check
~~~

For the hardware run, build both packaged solvers first. These commands create temporary model copies and reuse the snapshot area after the first withdrawal audit is complete. Keep their order. The last command rebuilds the report from the archived CSVs alone.

~~~powershell
foreach ($mode in 'cold','withdraw','shake') {
    & "$w/Check.exe" $assets "$w/Run" $mode
    if ($LASTEXITCODE) { throw "Release check failed in $mode" }
}
python -B "$d/Report.py" "$w/Run" $assets
python -B "$d/Report.py"
~~~
