# Suspended-grain measurements

[Test protocol](../README.md) · [Cold launches](cold.csv) · [Individual grains](drops.csv) · [Release heights](heights.csv) · [Stroke windows](windows.csv) · [Support graphs](support.csv)

![Release counts and drop distances](Suspension.svg)

## Release from rest

Every solver starts with 352 unsupported grains. Counts below require the same ID to remain within 50 µm of its starting position and clear of the initial bed for the whole sampled interval.

| Solver | 50 ms | 100 ms | 300 ms | 1 s | Exactly stationary at 1 s |
| --- | ---: | ---: | ---: | ---: | ---: |
| EXAMM - 9 | 352 | 352 | 352 | 352 | 352 |
| EXAMM - 10 DEM | 352 | 352 | 352 | 352 | 352 |
| EXAMM - 11 | 0 | 0 | 0 | 0 | 0 |

The vertical error is the root mean square difference from drag-free fall in mm. The 100 ms calculation excludes the 80 mm release. At 300 ms and 1 s contact with the bed is expected, so a ballistic error would be misleading.

| Solver | 50 ms error | 100 ms error | Stationary singles at 1 s | Raft members | Stack members |
| --- | ---: | ---: | ---: | ---: | ---: |
| EXAMM - 9 | 12.258 | 49.033 | 32 | 160 | 160 |
| EXAMM - 10 DEM | 12.258 | 49.033 | 32 | 160 | 160 |
| EXAMM - 11 | 1.338 | 2.816 | 0 | 0 | 0 |

### Does the shape change the fall?

Each number is the mean vertical drop in mm for the pre-impact subset. Rafts and stacks are averaged over their member IDs. The reference drops are 12.258 mm at 50 ms and 49.033 mm at 100 ms.

| Solver | Time | Single grains | Horizontal rafts | Vertical stacks |
| --- | ---: | ---: | ---: | ---: |
| EXAMM - 9 | 50 ms | 0.000 | 0.000 | 0.000 |
| EXAMM - 9 | 100 ms | 0.000 | 0.000 | 0.000 |
| EXAMM - 10 DEM | 50 ms | 0.000 | 0.000 | 0.000 |
| EXAMM - 10 DEM | 100 ms | 0.000 | 0.000 | 0.000 |
| EXAMM - 11 | 50 ms | 12.266 | 12.266 | 11.193 |
| EXAMM - 11 | 100 ms | 49.049 | 49.049 | 46.886 |

The next table isolates vertical stacks. Each entry averages the 24 eligible grains at that level after 100 ms, using the three upper release heights. A small drop near the top can reveal delayed motion even when every grain has started to fall.

| Solver | Bottom (mm) | Second | Middle | Fourth | Top (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| EXAMM - 9 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| EXAMM - 10 DEM | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| EXAMM - 11 | 49.049 | 48.608 | 48.552 | 48.492 | 39.731 |

### Did a grain start falling and then stop?

The [final 100 ms](tail.csv) are checked separately. A late stall must remain above the initial bed with at least 5 mm clearance and stay within 50 µm of its 900 ms position through 1 s. The last column excludes grains that were already motionless from release.

| Solver | Clear throughout final 100 ms | Still while clear | Still after earlier motion |
| --- | ---: | ---: | ---: |
| EXAMM - 9 | 352 | 352 | 0 |
| EXAMM - 10 DEM | 352 | 352 | 0 |
| EXAMM - 11 | 0 | 0 | 0 |

## Two seconds after the scoop clears the tray

Only grains disconnected from all supports at all five graph checks and still in all 121 frames qualify. The seed column counts those already disconnected at initialization with coordinates identical to their original values at the end. Initially connected counts grains originally connected to the tray. Previously detached grains can also move and freeze elsewhere.

| Slats | Solver | Detached and still | Unchanged seed | Initially connected | Gap >1 mm | Gap >5 mm |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 12 | EXAMM - 9 | 1,045 | 1,045 | 0 | 0 | 0 |
| 12 | EXAMM - 10 DEM | 1,346 | 1,344 | 2 | 1 | 0 |
| 12 | EXAMM - 11 | 0 | 0 | 0 | 0 | 0 |
| 21 | EXAMM - 9 | 683 | 683 | 0 | 0 | 0 |
| 21 | EXAMM - 10 DEM | 1,327 | 1,326 | 1 | 0 | 0 |
| 21 | EXAMM - 11 | 0 | 0 | 0 | 0 | 0 |

## Lift and raised hold

These intervals cover 150 ms during lift and 350 ms with the scoop raised. A stationary grain that remains connected to the scoop counts as supported.

| Slats | Solver | Lift, detached above 75 mm | Raised hold, all still above 75 mm | Raised hold, detached above 75 mm |
| ---: | --- | ---: | ---: | ---: |
| 12 | EXAMM - 9 | 0 | 0 | 0 |
| 12 | EXAMM - 10 DEM | 0 | 136 | 0 |
| 12 | EXAMM - 11 | 0 | 93 | 0 |
| 21 | EXAMM - 9 | 0 | 1 | 0 |
| 21 | EXAMM - 10 DEM | 0 | 0 | 0 |
| 21 | EXAMM - 11 | 0 | 2 | 0 |
