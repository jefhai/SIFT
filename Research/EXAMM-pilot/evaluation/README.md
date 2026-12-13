# Six new motions with the frozen occupancy forecaster

**Keeping the current basket occupancy produced the lowest pooled mean absolute error.** The hybrid rule reduced the raw model's error in every stroke. Compared with keeping the current value, its pooled mean absolute error increased by 35.7% while its root mean square error decreased by 2.0%. The fast lift and repeated dig were particularly difficult for the network.

The [challenge simulator](../challenge/Challenge.cpp) recorded six four-second GPU trajectories. Each of the 240 frames per trajectory includes current occupancy in grams. This is the summed mass of grain centres within the local measurement volume, which includes some bed material when submerged. The forecast target is the same measurement **six frames later** at 60 Hz, a 100 ms horizon. Each row below reports mean absolute error / root mean square error in grams.

| Motion | Keep current value | Raw EXAMM | Hybrid |
|---|---:|---:|---:|
| Stationary drain, 7 slats | 25.56 / 64.62 | 18.92 / 37.95 | 15.81 / 37.35 |
| Shake, 14 slats | 27.59 / 63.09 | 28.37 / 38.83 | 23.74 / 37.14 |
| Shake and partial tip, 20 slats | 23.61 / 40.50 | 22.03 / 30.04 | 19.65 / 29.15 |
| Manual-style sweep, 10 slats | 29.85 / 52.26 | 47.06 / 55.30 | 41.86 / 52.44 |
| Quick lift, 17 slats | 15.86 / 45.41 | 88.63 / 93.74 | 48.37 / 69.80 |
| Double dig, 22 slats | 31.65 / 46.41 | 65.11 / 71.79 | 59.75 / 69.47 |
| **Pooled** | **25.69 / 52.82** | **45.02 / 58.95** | **34.86 / 51.76** |

See [metrics.csv](metrics.csv) for full precision and [predictions.csv](predictions.csv) for each forecast and its target. The raw model returned 51 negative forecasts. Both other methods returned zero negative forecasts.

## What was held fixed

- [Candidate 950](../results/winner.bin), the pilot's selected weights, was frozen before scoring. No re-training, model selection or parameter adjustment used these six new trajectories.
- [ChallengeScore.cpp](ChallengeScore.cpp) uses the feature scales and upstream EXAMM interface from [Probe.cpp](../Probe.cpp). Each stroke starts with a fresh history. Only frames 0 through the current frame are visible to the predictor. All later input slots and all target slots are zero during inference. Targets from frames 6–239 are read separately for scoring.
- For every forecast we cross-checked the zero-masked input prefix against the original unbounded full-sequence output and a separate incremental call to the [generated C++ runtime model](../runtime/Model.h). Both maximum absolute differences were 0 g in the recorded run. Reproduction allows up to 0.0000001 g.
- The prespecified hybrid rule uses the current observation. Speeds are in metres per second and tilt rate is in radians per second.

```text
motion = clamp((abs(vertical_speed) + abs(forward_speed) + 0.07 * abs(tilt_speed)) / 0.075, 0, 1)
hybrid = held + motion * (clamp(raw, 0, 800) - held)
if held < 0.05 and height > 0.078 and vertical_speed >= 0 then hybrid = 0
```

The 1,404 overlapping pairs represent **six scripted strokes** on the same initial bed. We pool absolute and squared errors over individual pairs before calculating each metric. These scores compare forecasts against simulated occupancy. They do not establish whether a downstream contact refinement improves physics, reduces computation, or predicts weighed litter accurately.

## Reproduce

Use the [pilot's MinGW build](../README.md) to compile the probe and upstream static libraries. With the same LLVM-MinGW compiler available, run the following in PowerShell from this directory. The script verifies the saved model hash and regenerates the two local CSV reports.

```powershell
./Score.ps1 -Compiler clang++.exe -Build ../build -Exact ../../exact
```
