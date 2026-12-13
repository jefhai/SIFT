# Held-out scoop motions

These six trajectories measure how a frozen model handles unfamiliar actions. Reserve them for independent scoring. Fit the architecture, weights, feature scales and any correction gains on the separate development data. All six slat counts are absent from the original training and validation files.

Each file contains 240 consecutive frames at 60 Hz from the full **1,850,398-grain** D3D11 solver. Every sequence starts above a fresh copy of the same prepacked bed. The slats, movement and timings differ across files. These are scripted motions under the player's speed limits. They test new movements and aperture widths on one material and packing.

| Recording | Action | Yaw (rad) | Peak occupancy (g) | Persistence MAE (g) |
|---|---|---:|---:|---:|
| drain07.csv | Lift and hold still for 2.57 s without tipping | −0.15 | 528.28 | 25.56 |
| shake14.csv | Shake on two axes for 1.52 s, then tip | −0.15 | 556.68 | 27.59 |
| shake20.csv | Diagonal entry, shorter shake, partial tip and recovery | +0.18 | 524.27 | 23.61 |
| manual10.csv | Pause mid-sweep, reverse, dig forward and carry sideways | −0.15 | 419.71 | 29.85 |
| quick17.csv | Sweep 21 mm, lift immediately and tip after 0.10 s | −0.15 | 336.10 | 15.86 |
| double22.csv | Two short digs in the same bed with a partial pour between them | +0.08 | 381.00 | 31.65 |

## Scoring

Use the same [eight observations and local envelope](../GrainData.md) as the original pilot. The `held` field measures grams of material whose centres fall inside the basket volume, including buried bed. It can exceed supported mass. X position, lateral speed and yaw are deliberately absent from the common schema. A model must infer their effects from observable history. Shakes use 33 and 24 rad/s horizontal oscillations with 7.5 and 3.5 mm amplitudes and ten-frame ramps.

Reset recurrent state between files. For a six-frame forecast, compare the prediction at row *t* to the observed occupancy at row *t + 6*, for 234 pairs per file and 1,404 in all. Predicting unchanged occupancy gives **25.6867 g MAE and 52.8241 g RMSE** across all pairs. This is a short-horizon forecast with present mass measured. A solver that feeds back predicted mass requires a separate rollout test.

## Verification and regeneration

[Challenge.cpp](Challenge.cpp) runs eight 480 Hz solver steps per row, then stages the full positions buffer for CPU inspection. The original export took 21.505 s including transfers, checks and recording. All 2,664,573,120 inspected particle records had bounded finite positions and unchanged radii. The starting 8,357.80687684 g was conserved. The maximum planar, vertical and pitch speeds observed were 0.27231 m/s, 0.24961 m/s and 1.75385 rad/s, below the 0.29, 0.26 and 1.78 limits. [verification.json](verification.json) records the source hashes, file hashes, timing, motion limits and metrics for these specific recordings.

From Sift's root, use an x64 LLVM-MinGW compiler and a D3D11 GPU. The executable writes six files to the chosen output directory and prints measurements. Keep a separate destination for repeat captures as GPU operation order may vary.

```powershell
New-Item -ItemType Directory -Force -Path Checks | Out-Null
clang++.exe -std=c++20 -O3 -Wall -static Research/EXAMM-pilot/challenge/Challenge.cpp -o Checks/Challenge.exe -ld3d11 -ld3dcompiler_47
./Checks/Challenge.exe Assets/StreamingAssets/Approaches/02-Grain Checks/challenge-repeat
```
