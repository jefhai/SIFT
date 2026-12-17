# EXAMM‑18 and EXAMM‑19 benchmark

![Equal-work FPS and contact error](Comparison.svg)

## Windows player

D3D11, 1366 × 768. Every frame advances 20 ticks with a 150 RPM auger. Each entry combines two 40-frame blocks after 16 warm-up frames per block. One pixel is read back at the start and end of each block to wait for the GPU. The frame rate uses total frames divided by elapsed wall time and includes offscreen scene rendering.

| Grains | EXAMM-18 FPS | EXAMM-19 FPS | FPS gain | Frame time reduction |
|---:|---:|---:|---:|---:|
| 120,000 | 63.42 | 82.51 | 30.1% | 23.1% |
| 300,000 | 18.05 | 21.68 | 20.1% | 16.8% |

[Windows measurements](windows.csv)

## WebGPU


Edge 159.0.4402.55, 1366 × 768, nvidia, blackwell. Lower GPU times are better. FPS is measured in the rendered auger. Time advanced is simulated milliseconds per wall-clock second.

| Grains | Model | GPU median (ms) | GPU p95 (ms) | Rendered FPS | Time advanced (ms/s) |
|---:|---|---:|---:|---:|---:|
| 120,000 | EXAMM-18 | 16.58 | 16.78 | 68.25 | 964.4 |
| 120,000 | EXAMM-19 | 9.96 | 10.29 | 181.04 | 1005.1 |
| 300,000 | EXAMM-18 | 60.69 | 61.28 | 10.77 | 269.3 |
| 300,000 | EXAMM-19 | 42.86 | 44.04 | 15.17 | 377.5 |

Each solver ran 4 timed trials with 30 frames after 16 warm-up frames per trial. A solver frame advances exactly 20 physics ticks. The rendered measurement averages two independent 40-frame samples with normal frame pacing. It includes variable simulation work and the app’s automatic shadow policy.

## Reference checks

| Model | Full checks passed | Bare discharge height error, median (range) | Bare R90 error, median | Mat height error, median | Mat R90 error, median |
|---|---:|---:|---:|---:|---:|
| EXAMM-18 | 22/22 | 12.99% (3.40–18.37%) | 6.37% | 11.39% | 16.14% |
| EXAMM-19 | 22/22 | 15.02% (4.53–28.55%) | 4.33% | 11.83% | 16.31% |

The median uses four replays including the full suite. Both solvers receive the same recorded 5,043 incoming grains. Heights use the 99th percentile of grain tops. R90 is the radius containing 90% of grain centres. Values compare against the 24 kHz soft-sphere DEM at three seconds. These development checks use synthetic material assumptions.

## Contact RMSE on 5,000 fresh histories

| Output | EXAMM-18 | EXAMM-19 | Reduction |
|---|---:|---:|---:|
| Sliding | 0.193378 | 0.194299 | -0.5% |
| Rolling | 0.032334 | 0.032501 | -0.5% |
| Rebound | 0.012557 | 0.004054 | 67.7% |
| Recovery | 0.002449 | 0.000869 | 64.5% |

[EXAMM-18 checks](18/checks.txt) · [EXAMM-19 checks](19/checks.txt) · [GPU samples](performance.json) · [Adaptive frames](frames.json) · [20-tick rendered frames](fixed-frames.json)


## Change against EXAMM-18

The speed goal is 20% more frames per second. The contact goal is a 20% drop in the mean of the four per-response RMSE ratios. A negative reduction means worse accuracy. The full physics checks use the original thresholds.

| Measurement | EXAMM-18 | EXAMM-19 | Change toward goal | 20% goal |
|---|---:|---:|---:|---|
| Mean relative contact RMSE | 1 | 0.6719 | +32.81% | PASS |
| Pooled contact RMSE | 0.09824 | 0.098521 | -0.29% | MISS |
| Original relative contact RMSE | 1 | 0.67519 | +32.48% | PASS |
| Impacts relative contact RMSE | 1 | 0.62277 | +37.72% | PASS |
| Unseen relative contact RMSE | 1 | 0.67414 | +32.59% | PASS |
| Web rendered FPS at 120,000, 20 ticks | 58.668 | 96.142 | +63.87% | PASS |
| Web adaptive FPS at 120,000 | 68.254 | 181.04 | +165.25% | PASS |
| Web fixed-work solver FPS at 120,000 | 60.311 | 100.39 | +66.45% | PASS |
| Windows rendered FPS at 120,000 | 63.418 | 82.508 | +30.10% | PASS |
| Web rendered FPS at 300,000, 20 ticks | 16.243 | 22.549 | +38.82% | PASS |
| Web adaptive FPS at 300,000 | 10.772 | 15.166 | +40.79% | PASS |
| Web fixed-work solver FPS at 300,000 | 16.478 | 23.331 | +41.59% | PASS |
| Windows rendered FPS at 300,000 | 18.05 | 21.685 | +20.13% | PASS |
| Bare pour top99 error (%) | 12.989 | 15.018 | -15.63% | MISS |
| Bare pour r90 error (%) | 6.3659 | 4.3289 | +32.00% | PASS |
| Mat pour top99 error (%) | 11.387 | 11.835 | -3.94% | MISS |
| Mat pour r90 error (%) | 16.135 | 16.314 | -1.11% | MISS |

Relative contact RMSE gives each output equal weight after dividing by its own EXAMM-18 error. Pooled RMSE weights every scalar prediction equally and is dominated by the sliding classification. These are errors against the synthetic contact teacher. Pile results use the separate DEM reference. The three short repeats measure geometry at three seconds. The ten-second suite supplies the drift checks.

The browser may hit its frame cap or change how much simulated time it advances. The extra 20-tick browser test sets only the time increment and verifies actual angular travel on every frame. Its FPS uses total frames divided by elapsed time. Fixed-work solver FPS is the reciprocal of median GPU time and excludes rendering. Windows measures the full offscreen frame with a fixed workload.

## Repeatability against DEM

The full 22 checks above cover one run per model. This separate audit applies the same geometry limits to all four runs. A single exceedance fails repeatability. Heights and radii are in millimetres.

| Model | Run | Bare H99 | H99 error | Bare R90 | Mat H99 | Mat R90 | Geometry |
|---|---|---:|---:|---:|---:|---:|---|
| EXAMM-18 | [full](18/gpu.csv) | 5.937 | 8.89% | 319.95 | 12.164 | 64.99 | 10/10 |
| EXAMM-18 | [a](18a/gpu.csv) | 6.384 | 17.08% | 315.09 | 12.315 | 65.22 | 10/10 |
| EXAMM-18 | [b](18b/gpu.csv) | 5.637 | 3.40% | 328.87 | 12.467 | 65.20 | 10/10 |
| EXAMM-18 | [c](18c/gpu.csv) | 6.453 | 18.37% | 317.14 | 12.245 | 65.19 | 10/10 |
| EXAMM-19 | [full](19/gpu.csv) | 5.699 | 4.53% | 320.01 | 12.318 | 65.08 | 10/10 |
| EXAMM-19 | [a](19a/gpu.csv) | 6.341 | 16.30% | 309.61 | 12.336 | 65.04 | 10/10 |
| EXAMM-19 | [b](19b/gpu.csv) | 6.201 | 13.74% | 315.28 | 12.322 | 65.53 | 10/10 |
| EXAMM-19 | [c](19c/gpu.csv) | 7.009 | 28.55% | 303.11 | 12.529 | 64.81 | 9/10 |

Bare-floor DEM at three seconds had H99 of 5.452 mm and R90 of 299.48 mm. Each run uses the same 5,043 incoming grains. Contact order can vary between GPU dispatches. This audit does not isolate a cause for the variation.

- EXAMM-18 PASS · 40/40 geometry checks
- EXAMM-19 FAIL · 39/40 geometry checks
- EXAMM-19, run c, bare pour top99 error measured 28.55% against a 20% limit.

[Implementation trials](Development/README.md) · [Windows seed verification](windows-proof.txt) · [Artifact checksums](artifacts.json)
