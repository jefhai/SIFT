# Full-bed release and withdrawal

[Methods](../README.md) · [Recomputed errors](errors.csv) · [Binary hashes](manifest.csv)

## Original release fixture

Each run relocates the same 352 grain IDs. EXAMM - 11 uses its archived observations. Vertical position errors use only pre-impact IDs. The free-fall distance is 12.258 mm after 50 ms and 49.033 mm after 100 ms.

| Time | Eligible IDs | EXAMM - 11 RMSE (mm) | EXAMM - 12 RMSE (mm) |
|---|---:|---:|---:|
| 50 ms | 352 | 1.338 | 0.029 |
| 100 ms | 264 | 2.816 | 0.078 |

The fifth grain in each eligible stack fell a mean of 39.731 mm in version 11 and 48.841 mm in version 12. The corresponding lateral RMS motion of raft grains was 0.348 and 0.347 mm.

[Cold starts](Cold-cold.csv) · [Positions](Cold-drops.csv) · [Last 100 ms](Cold-tail.csv)

## Longer columns

![Vertical error by column depth](Columns.svg)

Both solvers ran on the same 804 relocated IDs. The first five depths span the fitted range. Depth 22 tests extrapolation. The grouped rows weight every grain equally. The final two columns isolate the top level.

| Depth | IDs | 11 RMSE (mm) | 12 RMSE (mm) | 11 top drop (mm) | 12 top drop (mm) |
|---|---:|---:|---:|---:|---:|
| 2 | 24 | 0.497 | 0.012 | 48.330 | 49.028 |
| 5 | 60 | 4.177 | 0.111 | 39.731 | 48.847 |
| 8 | 96 | 6.831 | 0.183 | 39.218 | 48.683 |
| 12 | 144 | 11.774 | 0.178 | 30.924 | 48.688 |
| 18 | 216 | 18.585 | 0.155 | 17.225 | 48.739 |
| 22 | 264 | 22.316 | 14.590 | 11.900 | 14.767 |
| 2-18 | 540 | 13.615 | 0.160 | — | — |
| All | 804 | 16.971 | 8.361 | — | — |

**The limit appears at level 19.** In the 22-grain columns the mean fall after 100 ms was 48.739 mm at level 18 and 14.865 mm at level 19 in EXAMM - 12. The upper two levels of every 22-grain stack were still stationary at 50 ms in both versions. At 400 Hz that observation comes after 20 updates. The release signal can travel only one link per update in these stacks.

[Cold starts](Long-cold.csv) · [Positions](Long-drops.csv) · [Every level](levels.csv) · [Last 100 ms](Long-tail.csv)

## Stationary IDs above the initial bed

The first four counts require an ID to stay within 50 µm of its initial position through the indicated time and at least 5 mm above the initial bed. The final column starts a fresh motion check from 900 ms to 1 s. Material can pile up after impact. This height screen alone cannot distinguish support from suspension.

| Set | Solver | 50 ms | 100 ms | 300 ms | 1 s | Late flags |
|---|---|---:|---:|---:|---:|---:|
| Cold | EXAMM - 11 | 0 | 0 | 0 | 0 | 0 |
| Cold | EXAMM - 12 | 0 | 0 | 0 | 0 | 0 |
| Long | EXAMM - 11 | 24 | 0 | 0 | 0 | 108 |
| Long | EXAMM - 12 | 24 | 0 | 0 | 0 | 0 |

## Lift, hold and tool withdrawal

An ID must stay disconnected from tray and tool at every graph sample and within 50 µm of its starting location at every sampled frame. The final column lists all disconnected grains at the last instant, including moving grains.

| Slats | Solver | Lift | Hold | After withdrawal | Detached at end |
|---:|---|---:|---:|---:|---:|
| 12 | EXAMM - 11 | 0 | 0 | 0 | 0 |
| 12 | EXAMM - 12 | 0 | 0 | 0 | 0 |
| 21 | EXAMM - 11 | 0 | 0 | 0 | 0 |
| 21 | EXAMM - 12 | 0 | 0 | 0 | 0 |

[Observation windows](windows.csv) · [Support graphs](support.csv) · [EXAMM - 12 poses](capture.csv)

Each configuration has one run. The release model and the other learned contact functions changed together. A direct comparison cannot attribute all observed changes to a single component.
