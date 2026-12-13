# Independent CPU plate assay

This sensitivity study asks how a small stratified sample drains under the prescribed horizontal drive. It uses the offline [DEM forces](../../Data/Generate.cpp) and a separate multi-contact plate implementation. It runs independently of the trained networks and all scene DLLs. It does **not** supply ground truth for a dense scoop.

[Reference.cpp](Reference.cpp) reuses the seven diameter classes and target mixture in [Grain.cpp](../../../02-Grain/Grain.cpp). Rounding cumulative number fractions to 144 grains gives counts of 32, 30, 29, 24, 17, 9 and 3 in ascending size. Six new seeds shuffle these radii into jittered 6 × 6 × 4 piles with 3.4 mm spacing. Each starts with 0.64815 g above the slats. Matching seeds use identical initial positions and radii across settings. After 0.10 s of settling, stationary and driven branches clone the entire same state, including spin and contact history.

The ideal plate has 3 mm wide, 3 mm thick bars at pitch 109 mm divided by the bar count plus one. It allows independent contacts on both rims of a gap. Ideal co-moving walls at ±53 and ±52 mm prevent lateral escape. Pitch is −0.09 radians and yaw −0.15. At 60 Hz the target horizontal offsets are 9 sin(33t) and 4 sin(24t) mm, limited jointly to 0.29 m/s. Each frame interpolates linearly. After two seconds the target returns to the origin and the simulation continues for half a second. A grain leaves permanently once the whole sphere clears the underside. There is no central rib, excavation, underlying bed, recapture, clumping or rolling-resistance couple.

## Mass remaining at 2.5 s

Means as percentages of the original poured mass, over six seeds. The [raw records](retained.csv) include the common settled mass, survivor count and count of survivors wider than the opening. Friction applies to the moving support and perimeter. Pair friction stays at 0.56. The refined runs start from the same 224-step preparation.

| Bars | Friction | Substeps per 1/120 s | After settling | Held still | Shaken |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | 0.22 | 224 | 24.79% | 0.00% | 0.00% |
| 12 | 0.38 | 224 | 25.93% | 0.00% | 0.00% |
| 12 | 0.56 | 224 | 26.11% | 0.22% | 0.00% |
| 12 | 0.38 | 448 | 25.93% | 0.00% | 0.00% |
| 21 | 0.22 | 224 | 86.61% | 55.94% | 53.43% |
| 21 | 0.38 | 224 | 87.73% | 55.08% | 53.43% |
| 21 | 0.56 | 224 | 88.48% | 55.10% | 53.43% |
| 21 | 0.38 | 448 | 87.73% | 55.78% | 53.43% |

With 21 bars, all 29 grains wider than the 1.955 mm gap remained in every run. Together they account for 53.43% of loaded mass in this stratified sample. Every driven 21-bar run ended with exactly those grains. At 0.25 s the nominal driven case still held 61.19% compared with 59.70% for the stationary case. This ordering reversed later. Under the nominal friction, halving the timestep moved the 21-bar stationary endpoint by 0.70 percentage points. No sampled centre crossed inside a bar during the microsteps. Compliant contacts still reached 32.2% overlap relative to a grain radius.

The 12-bar gap of 5.385 mm exceeds every sampled diameter. The two loads diverge in how much can drain during the initial settling period alone. Contact history, pile depth and the definition of retained mass differ from the full-tool tests, so use these numbers to interpret sensitivity only. The parameters have no independent real-litter calibration.

## Reproduce

Use C++20 from this folder. The executable uses two CPU workers.

```powershell
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Reference.cpp -o Reference.exe
.\Reference.exe retained.csv
```
