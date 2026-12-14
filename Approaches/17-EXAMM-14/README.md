# EXAMM‑14 · Longer training and Sand transfer

[Interactive litter fit](Train/README.md) · [Full-bed results](Bench/README.md) · [Sphere removal study](Crater/README.md) · [Sand training](Sand/README.md) · [Local dashboard](Sand/Training.html)

## Litter scene

Choose **F7** from the menu. **F6** retains EXAMM‑13. Both start with 1,850,398 grains. **B** switches between the scoop and the sphere while retaining the bed. EXAMM14.dll and Impact14.dll use the 432-update litter motion checkpoint. The EXAMM‑13 binary still uses its original 144 updates.

The controlled lift improved from 20.95 to 19.87 mm position error. The local compact TRACE comparison measured 4.46 mm. A three-run measurement of the standard scoop placed mean GPU time at 19.56 ms per frame compared with 17.85 for EXAMM‑13. A rising top surface can still accompany drainage. See the [slat and load experiments](Bench/README.md).

The [sphere removal study](Crater/README.md) found that after 500 ms the old sphere volume contained 40.3% of its pre-impact grain-centre count in EXAMM‑14 and 46.7% in EXAMM‑13. Stationary grains around the upper lip had possible support from neighbours. The experiment does not establish that every apparent contact provided physically plausible support.

## Sand experiment

The separate [Sand readouts](Sand/README.md) share the extended recurrent core but learn different weights for the public 2D and 3D domains. They run offline. Their test results do not describe the player’s response to a scoop or sphere.

| Mean trajectory RMSE ↓ | EXAMM‑13 | EXAMM‑14 | Published TRACE |
|---|---:|---:|---:|
| 2D-Sand · 30 scenes | 0.24014 | 0.13669 | 0.09326 |
| 3D-Sand · 100 scenes | 0.19890 | 0.09559 | 0.09891 |

The average 3D difference is small and uncertain. EXAMM‑14 had lower error on 48 of 100 scenes. The [published appendix](https://arxiv.org/html/2609.02991v2#A1.T4) provides the per-scene comparator. Neither dimension reaches our 30% error reduction goal.

## Build

From the repository root run `./Tools/Build-EXAMM14.ps1 -Compiler clang++.exe` after the earlier solver builds, then rebuild the Unity player. The [native build](../../Tools/Build-EXAMM14.ps1) exports the motion checkpoint and compiles the scoop and sphere shaders. The player passed 17 scene cycles, 15 reloads and all 19 sphere configurations. The [Sand workflow](Sand/README.md#reproduce) builds separate executables.
