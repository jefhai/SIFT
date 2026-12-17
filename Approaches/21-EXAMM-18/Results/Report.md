# EXAMM‑17 and EXAMM‑18 benchmark

## Windows player

D3D11, 1366 × 768. Every frame advances 20 ticks with a 150 RPM auger. Each entry combines two 40-frame blocks after 16 warm-up frames per block. One pixel is read back at the start and end of each block to wait for the GPU. The frame rate uses total frames divided by elapsed wall time and includes offscreen scene rendering.

| Grains | EXAMM-17 FPS | EXAMM-18 FPS | FPS gain | Frame time reduction |
|---:|---:|---:|---:|---:|
| 120,000 | 41.17 | 63.16 | 53.4% | 34.8% |
| 300,000 | 10.77 | 17.95 | 66.6% | 40.0% |

[Windows measurements](windows.csv)

## WebGPU


Edge 159.0.4402.55, 1366 × 768, nvidia, blackwell. Lower GPU times are better. FPS is measured in the rendered auger. Time advanced is simulated milliseconds per wall-clock second.

| Grains | Model | GPU median (ms) | GPU p95 (ms) | Rendered FPS | Time advanced (ms/s) |
|---:|---|---:|---:|---:|---:|
| 120,000 | EXAMM-17 | 23.99 | 24.38 | 29.52 | 667.0 |
| 120,000 | EXAMM-18 | 16.45 | 16.84 | 58.54 | 948.6 |
| 300,000 | EXAMM-17 | 85.85 | 86.84 | 7.48 | 186.9 |
| 300,000 | EXAMM-18 | 61.01 | 61.87 | 10.90 | 272.5 |

Each solver ran 4 timed trials with 30 frames after 16 warm-up frames per trial. A solver frame advances exactly 20 physics ticks. The rendered measurement averages two independent 40-frame samples with normal frame pacing. It includes variable simulation work and the app’s automatic shadow policy.

## Reference checks

| Model | Full checks passed | Bare discharge height error, median (range) | Bare R90 error, median | Mat height error, median | Mat R90 error, median |
|---|---:|---:|---:|---:|---:|
| EXAMM-17 | 20/22 | 29.17% (25.86–30.30%) | 6.53% | 12.83% | 13.57% |
| EXAMM-18 | 22/22 | 13.96% (9.00–19.76%) | 3.97% | 11.96% | 15.95% |

The median uses four replays including the full suite. Both solvers receive the same recorded 5,043 incoming grains. Heights use the 99th percentile of grain tops. R90 is the radius containing 90% of grain centres. Values compare against the 24 kHz soft-sphere DEM at three seconds. These development checks use synthetic material assumptions.

## Contact RMSE on 5,000 fresh histories

| Output | EXAMM-17 | EXAMM-18 | Reduction |
|---|---:|---:|---:|
| Sliding | 0.216102 | 0.193378 | 10.5% |
| Rolling | 0.049893 | 0.032334 | 35.2% |
| Rebound | 0.015727 | 0.012557 | 20.2% |
| Recovery | 0.002902 | 0.002449 | 15.6% |

[EXAMM-17 checks](17/checks.txt) · [EXAMM-18 checks](18/checks.txt) · [GPU samples](performance.json) · [Frame completion times](frames.json)
