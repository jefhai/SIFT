# Shaking and drainage

The production dig measures pickup and drainage together. The equal-load test removes the pickup difference. Both advance all 1,850,398 grains. Each table reports one run per condition. The recorded GPU was an RTX 5070 Ti.

Each trial compares a stationary pose with 2 s of lateral motion followed by a 0.5 s return and settling interval. The horizontal targets are 9 sin(33t) and 4 sin(24t) mm at 60 Hz with a 0.29 m/s speed cap. Pitch stays at −0.09 radians and yaw at −0.15. The clear openings are 5.385 mm at 12 slats and 1.955 mm at 21.

## After excavation

[Review.cpp](Review.cpp) follows 101 frames of the [same stroke](../Check/Trial.cpp) before frame zero. It then tracks the IDs initially inside the basket. The basket measurement counts centres above 75 mm in world space and inside a local 106 × 50 × 128 mm prism above the slats. A grain may leave and return. Entry by other IDs affects total basket mass but cannot increase the tracked cohort. Independent pickups can differ across hold and shake even for the same DLL.

![After excavation, retention during hold and shake at each slat count](Review.svg)

All gram values below are total basket mass. Percentages use the original IDs in each run. Columns marked H and S refer to hold and shake.

| Slats | Solver | Start H (g) | Start S (g) | End H (g) | End S (g) | Retained H | Retained S |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 106.55 | 106.27 | 37.93 | 8.57 | 35.60% | 8.07% |
| 12 | TRACE | 27.30 | 26.88 | 11.43 | 0.71 | 41.68% | 2.63% |
| 12 | EXAMM - 8 | 33.27 | 33.03 | 24.84 | 6.14 | 74.29% | 18.55% |
| 12 | EXAMM - 9 | 9.94 | 10.22 | 3.97 | 0.00 | 39.99% | 0.00% |
| 21 | Grain GPU | 199.31 | 198.05 | 154.00 | 64.74 | 77.26% | 32.55% |
| 21 | TRACE | 174.42 | 174.06 | 142.77 | 76.38 | 81.70% | 43.86% |
| 21 | EXAMM - 8 | 29.36 | 29.13 | 25.24 | 19.38 | 85.73% | 65.27% |
| 21 | EXAMM - 9 | 93.42 | 93.22 | 86.71 | 72.05 | 92.77% | 76.54% |

## Equal starting load

[Equal.cpp](Equal.cpp) places the same 10,316 IDs weighing 44.9695 g in each basket. Frame −1 is the untouched load. Frame zero follows a 2.5 mm vertical lift. Percentages below and on the chart use frame −1 as denominator. The chart starts at frame zero so the first drop includes the response to that lift. [Protocol and diagnostics](Equal.md).

![Equal load, retention during hold and shake at each slat count](Equal.svg)

| Slats | Solver | End H (g) | End S (g) | Retained H | Retained S | H minus S (pp) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 7.432 | 0.188 | 16.53% | 0.42% | 16.11 |
| 12 | TRACE | 3.749 | 0.733 | 8.34% | 1.63% | 6.71 |
| 12 | EXAMM - 9 | 1.697 | 0.000 | 3.77% | 0.00% | 3.77 |
| 21 | Grain GPU | 24.585 | 13.470 | 54.67% | 29.95% | 24.72 |
| 21 | TRACE | 23.387 | 14.557 | 52.01% | 32.37% | 19.64 |
| 21 | EXAMM - 9 | 31.621 | 27.037 | 70.32% | 60.12% | 10.19 |

## GPU time and contact diagnostics

D3D11 timestamps bracket the solver dispatch for each simulated 1/60 s frame after excavation. The mean and nearest-rank 95th percentile use frames 1–120 of each shake run. Readback, CPU analysis and drawing are outside this interval. Times include all solver passes, so these figures cannot isolate neural inference or predict rendered frame rate.

Bar diagnostics count centres inside the 3 mm thick slats away from ribs. Peak counts are simultaneous and affected-frame counts include frames 0–150. A zero count cannot exclude partial overlap or between-frame penetration.

| Slats | Solver | Mean (ms) | P95 (ms) | Peak inside, H | Peak inside, S | Frames affected, S |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 9.91 | 14.30 | 0 | 0 | 0 |
| 12 | TRACE | 33.10 | 33.88 | 0 | 0 | 0 |
| 12 | EXAMM - 8 | 1.99 | 2.98 | 0 | 3 | 17 |
| 12 | EXAMM - 9 | 19.22 | 20.34 | 0 | 0 | 0 |
| 21 | Grain GPU | 17.19 | 20.93 | 0 | 0 | 0 |
| 21 | TRACE | 50.73 | 54.99 | 0 | 0 | 0 |
| 21 | EXAMM - 8 | 2.10 | 4.69 | 1 | 11 | 80 |
| 21 | EXAMM - 9 | 21.20 | 22.43 | 0 | 0 | 0 |

Equal-load diagnostics use only the seeded cohort for bar and isolation tests. Each pair below reports hold then shake. A crossing flags a frame segment interpolated through a bar. Persistent isolation requires five consecutive observations of less than 1 µm movement while clear of nearby grains and modelled surfaces. Tray violations use the entire bed.

| Slats | Solver | Peak inside H / S | Crossing flags H / S | Peak persistent isolation H / S | Peak tray violations H / S |
| ---: | --- | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 12 | TRACE | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 12 | EXAMM - 9 | 1 / 2 | 4 / 4 | 0 / 0 | 0 / 0 |
| 21 | Grain GPU | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 21 | TRACE | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 21 | EXAMM - 9 | 2 / 2 | 2 / 2 | 0 / 0 | 0 / 0 |

## Interpretation

- With 12 slats, EXAMM - 9 picked up 10.22 g before shaking compared with 33.03 g for EXAMM - 8. On the equal load its final retained share differed from TRACE by -1.63 percentage points. The GPU time reduction relative to TRACE was 41.9% on the post-dig shake.
- With 21 slats, EXAMM - 9 picked up 93.22 g before shaking compared with 29.13 g for EXAMM - 8. On the equal load its final retained share differed from TRACE by +27.75 percentage points. The GPU time reduction relative to TRACE was 58.2% on the post-dig shake.

Less retained mass can reflect sifting, lateral spillage, motion through solid bars or failure to lift grains. A large retained share can reflect jamming or stalled motion. Neither endpoint ranks physical accuracy. The local TRACE implementation is a runtime comparator. These timings do not measure the published paper’s implementation.

In a separate [small CPU test](Reference/README.md), the 12-bar plate drained completely at nominal friction. With 21 bars, 55.08% remained after holding and 53.43% after shaking. The 29 oversize spheres alone accounted for 53.43% of that stratified sample. This ideal plate has retaining walls and no central rib. Its loss criterion is full clearance below the plate, unlike leaving a basket prism. It supplies a sensitivity check only. The [training corpus](../Data/README.md) covers the 21-bar gap but has narrower openings than the 12-bar case. Neither the complete scoop nor repeated shaking appears in those training cases.

![Independent small plate study with different vertical scales for each opening](Reference/Plate.svg)

## Reproduce

Build the scene DLLs first. From the project root, use a fresh output directory for the excavation logs and follow [Equal.md](Equal.md) for the matching load logs.

```powershell
$src = 'Approaches/12-EXAMM-9/Shake'
$assets = 'Assets/StreamingAssets/Approaches'
$work = 'Checks/Examm9'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -static -municode '-Wl,--threads=1' "$src/Review.cpp" -ld3d11 -o "$work/Review.exe"
& "$work/Review.exe" $assets "$work/prior.csv" prior
& "$work/Review.exe" $assets "$work/new.csv" new
```

The archived [dig frames](Review.csv) and [equal-load frames](Equal.csv) preserve the raw columns. Run `python Report.py --archived` from this folder to redraw the charts and tables. To merge new runs, pass the directory containing prior.csv, new.csv, Equal/Prior/equal.csv and Equal/New/equal.csv instead. The report generator uses Python 3.10+ and its standard library.
