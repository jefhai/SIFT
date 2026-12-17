# EXAMM-20 · 300,000 grains

## EXAMM-20 from release to ten seconds

This run includes the first 250 ms of finer steps. EXAMM-20 runs 4,305 actual physics updates over 600 frames. The first 15 frames use 14 updates each and subsequent frames use 7. Each 60-frame block advances one simulated second. FPS is total frames divided by elapsed wall time. The range describes blocks, not individual frames.

| Platform | 600 frames, FPS | Block range, FPS | Blocks ≥60 | Mean ≥60 |
|---|---:|---:|---:|---|
| Windows D3D11 | 71.18 | 62.79–73.55 | 10/10 | PASS |
| Edge WebGPU | 70.53 | 65.65–72.85 | 10/10 | PASS |

## Matched short trials

RTX 5070 Ti, 1366 × 768, 150 rpm, mat enabled. Same initial centres and radii within each platform. Two 40-frame trials in reversed order after 16 warm-up frames, with 1/60 s of physics per frame. The last two columns measure WebGPU simulation alone via GPU timestamps.

| Grains | Profile | Steady Hz | Windows FPS | Edge FPS | Median ms | p95 ms |
|---:|---|---:|---:|---:|---:|---:|
| 120,000 | EXAMM-19 | 1200 | 83.18 | 84.64 | 9.96 | 10.22 |
| 120,000 | 20 fixed-rate control | 1200 | 96.86 | 103.23 | 8.59 | 8.91 |
| 120,000 | EXAMM-20 | 420 | 267.08 | 179.98 | 3.47 | 3.74 |
| 300,000 | EXAMM-19 | 1200 | 21.27 | 22.43 | 43.19 | 44.24 |
| 300,000 | 20 fixed-rate control | 1200 | 27.98 | 30.35 | 31.92 | 32.70 |
| 300,000 | EXAMM-20 | 420 | 73.31 | 72.20 | 13.17 | 14.75 |

## Physics validation

One point per inherited WebGPU check. The bare and mat fixtures use synthetic reference data. See each linked checklist for thresholds and actual values. Contact losses are snapshots, not cumulative counts.

| Profile | Passed | Peak dropped contacts, 300k idle | Final idle kinetic energy, J/kg |
|---|---:|---:|---:|
| [EXAMM-19](19/checks.txt) | 22/22 | 0 | 1.61843e-05 |
| [20 fixed-rate control](20/checks.txt) | 21/22 | 0 | 1.61361e-05 |
| [EXAMM-20](20fast/checks.txt) | 21/22 | 0 | 0.000189682 |

### 20 fixed-rate control failures

```
FAIL | bare pour top99 error (%)              |   21.31348 <= 20
```

### EXAMM-20 failures

```
FAIL | bare pour top99 error (%)              |   21.67209 <= 20
```

## Correction against the first 420 Hz attempt

These are the first complete runs of the two solver versions. Comparisons are against the same computational reference. Changes include the trained weights, release timestep, storage capacity and projection schedule.

| Metric | Original | Corrected | Limit |
|---|---:|---:|---:|
| bare restitution max absolute error | 0.00704 | 0.00650 | 0.05 |
| bare cone slope error (deg) | 8.41298 | 0.48091 | 3 |
| bare cone r90 error (%) | 5.91869 | 0.87900 | 5 |
| bare cone top99 error (%) | 15.96637 | 1.15891 | 5 |
| bare cone last-second RMS drift (mm) | 0.39796 | 0.04731 | 0.1 |
| bare pour r90 error (%) | 9.90732 | 8.95546 | 20 |
| bare pour top99 error (%) | 5.76822 | 21.67209 | 20 |
| bare pour last-second RMS drift (mm) | 0.06320 | 0.02714 | 0.1 |
| mat restitution max absolute error | 0.00699 | 0.00610 | 0.05 |
| mat cone slope error (deg) | 4.45505 | 0.38602 | 3 |
| mat cone r90 error (%) | 4.06598 | 0.71302 | 5 |
| mat cone top99 error (%) | 12.85995 | 0.75544 | 5 |
| mat cone last-second RMS drift (mm) | 0.21050 | 0.03810 | 0.1 |
| mat pour r90 error (%) | 23.52725 | 18.57981 | 20 |
| mat pour top99 error (%) | 0.33931 | 8.43591 | 20 |
| mat pour last-second RMS drift (mm) | 0.28916 | 0.07944 | 0.1 |

## Repeatability of EXAMM-20

Four additional runs repeat the 10 geometry comparisons. The cone is evaluated at 4 s and the pour at 3 s. An angle is measured in degrees, other errors in percent. The initial suite above remains separate.

| Trial | Passed | Bare pour height error | Mat pour radius error | Failed thresholds |
|---|---:|---:|---:|---|
| 1 | 10/10 | 9.67% | 18.87% | None |
| 2 | 10/10 | 8.24% | 18.33% | None |
| 3 | 10/10 | 5.84% | 18.57% | None |
| 4 | 10/10 | 4.08% | 18.45% | None |

Repeatability PASS with 40/40 comparisons within limits.

## Moving auger at 300,000 grains

An additional run reads back the last physics update of every frame for ten seconds. Counts are directed contacts that did not fit in a grain’s history slots. A zero only covers the sampled updates. Mat occupancy is the number of grains near the mat surface at the end.

| Profile | Frames with losses | Peak lost | Peak grains affected | Final mat occupancy |
|---|---:|---:|---:|---:|
| [EXAMM-19](19/drive300k.csv) | 2/600 | 70 | 49 | 4,112 |
| [20 fixed-rate control](20/drive300k.csv) | 2/600 | 299 | 178 | 4,162 |
| [EXAMM-20](20fast/drive300k.csv) | 0/600 | 0 | 0 | 4,507 |

## Contact prediction

RMSE on 5,000 fresh synthetic contact histories. A positive change means higher error. The control and release solver use the same refitted cell.

| Output | EXAMM-19 | EXAMM-20 | Error change |
|---|---:|---:|---:|
| Sliding | 0.1942989 | 0.1923364 | -1.01% |
| Rolling | 0.0325013 | 0.0342270 | +5.31% |
| Rebound | 0.0040544 | 0.0045603 | +12.48% |
| Recovery | 0.0008689 | 0.0009905 | +13.99% |

### Refit on mixed step sizes

RMSE on 5,000 extra 420 Hz histories including sustained slow contacts. Positive reductions indicate lower error relative to the first EXAMM-20 cell.

| Output | EXAMM-19 | First EXAMM-20 | Refit | Reduction |
|---|---:|---:|---:|---:|
| Sliding | 0.2018850 | 0.2021896 | 0.1964866 | +2.82% |
| Rolling | 0.0369498 | 0.0396674 | 0.0355896 | +10.28% |
| Rebound | 0.0041859 | 0.0049008 | 0.0046399 | +5.32% |
| Recovery | 0.0028221 | 0.0024818 | 0.0009719 | +60.84% |

Largest absolute output difference from native replay across D3D11 and WebGPU was 3.86e-05. This verifies the exported cell on short sequences. It does not verify a long rollout.

The measurements apply to the Auger scene on this machine. The internal 1,200 Hz control isolates the change in integration and projection. Repeated tuning on the reference cases limits how far these scores generalize. See the [study notes](../README.md).
