# More full-population trajectories

Thirty scripted runs extend the [GPU pilot](../GrainData.md). Every trajectory starts from a fresh copy of the shipped 1,850,398-grain packing. Each has a separate motion seed and its own sequence of targets that mimic manual scoop motion. Each CSV spans four seconds with 240 rows at 60 Hz, eight 480 Hz solver steps per row.

## Data splits

The filename suffix identifies the episode. Read the actual number of slats from the first column. Each training, validation and blind motion seed was assigned before simulation. The splits cover different actions on the same material and bed packing. Slat counts can recur across splits.

| Files | Episodes | Observations | 100 ms forecast pairs | Use |
|---|---:|---:|---:|---|
| train01–train22 | 22 | 5,280 | 5,148 | Training and fitting feature transforms |
| valid01–valid04 | 4 | 960 | 936 | Model selection |
| blind01–blind04 | 4 | 960 | 936 | Independent scoring after fixing the model |

Use the [challenge set](../challenge/README.md) separately. Avoid combining folders by bare filename as some episode names also occur in the original pilot. Preserve temporal order within each CSV and reset recurrent state between files. The CSV contains no pre-shifted targets. For the pilot's six-step forecast, the last valid input is row 233 and the last target is row 239, counting from zero.

## Motions

[Diverse.cpp](Diverse.cpp) defines the split, movement types and seeds. A deterministic random stream varies initial lateral and longitudinal positions, yaw, entry time, cutting depth, stroke length, target pitch, speed and pause duration. The controller moves toward its target while enforcing the tray extents and clearance from the floor. Every pose is checked before solving. Horizontal speed is limited to 0.29 m/s, vertical speed to 0.26 m/s and pitch speed to 1.78 rad/s.

| Family | Action |
|---|---|
| Drain | Hold the scoop stationary after lifting, then begin pouring. |
| Shake | Oscillate in both horizontal axes while raised. The commanded amplitudes are 9 and 4 mm with angular frequencies of 33 and 24 rad/s, subject to the speed limit. |
| Reverse | Pause, pull back across the bed, then push forward and lift. |
| Flick | Release after a short stroke, tip quickly, recover and shake. |
| Redig | Partially pour, reposition, dig back into the disturbed bed and lift again. |
| Skim | Pause, skim upward, then cut back down and lift. |

## Fields and interpretation

The eight raw fields are `slats,height,forward,pitch,vertical_speed,forward_speed,tilt_speed,held`. The positions are the world Y and Z coordinates in metres, and pitch is in radians. Rates are backward differences per second. The first frame has zero rates. The input omits lateral motion and yaw, so otherwise similar observations can have different futures.

The raw `held` value is **occupancy in grams**. Each frame sums the sphere masses of all grain centres inside the scoop's rectangular local bounds of ±53 mm in X, 0 to 42 mm in Y and ±64 mm in Z. The volume includes buried bed material and grains in transit. This measure can exceed the supported load. It is available from the full solver during recording. A rollout with estimated occupancy tests a different prediction task from one supplied with the measured value each step.

## Reproduction

From the Sift root with LLVM-MinGW clang++ and a D3D11 GPU, run the following in PowerShell. Keep the original files for comparison as GPU operation order can vary. Use a new output directory to preserve the archived observations.

```powershell
New-Item -ItemType Directory -Force -Path Checks | Out-Null
clang++.exe -std=c++20 -O3 -Wall -static Research/EXAMM-pilot/diverse/Diverse.cpp -o Checks/Diverse.exe -ld3d11 -ld3dcompiler_47
./Checks/Diverse.exe Assets/StreamingAssets/Approaches/02-Grain Checks/diverse-repeat
```

The executable writes the 30 raw trajectories, prints timings and checks particle positions and radii at each frame. The original export took 98.910 seconds for 7,200 frames and 57,600 solver steps. All 13,322,865,600 particle records had finite positions within the bounds and unchanged radii. The [verification manifest](verification.json) records hashes, motion seeds, slat counts, observed speeds and timings. The manifest omits blind target statistics and forecast errors to keep them outside model selection.

Using the present occupancy as a six-frame forecast gave 26.029 g mean absolute error on training and 23.794 g on validation. The corresponding root mean square errors were 55.592 g and 53.857 g. These are persistence baselines computed over all valid pairs within each split.
