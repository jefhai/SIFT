# EXAMM - 13 | Load transport and release

**An experimental solver for 1,850,398 grains.** Select **F6** in the SIFT menu. **F5** opens EXAMM - 12 and **5** opens the local TRACE comparison. All three load separate DLLs and start with identical grain IDs, positions and radii.

**Sand transfer test** · [Table 5 comparison with MPM](Table5/README.md) covers 30 two-dimensional and 100 three-dimensional test trajectories. It includes raw timings and position errors for the frozen model.

**Cannonball mode** is available from the toolbar or **B**. It shares the running bed with the scoop. See [controls, coupling and impact checks](Impact/README.md). All timing and accuracy results below refer to the original scoop protocol.

**The pile still rises when the scoop stops.** Tracking the grains shows a loss of mass over the deck during the rise. Changing the network reduced compression but also changed pickup substantially. A second test with an identical starting load exposed premature drainage. Version 13 missed both the position accuracy and GPU timing goals.

![EXAMM - 13 at the first hold frame in the Windows player](Results/Lift.png)

[Original plan](PLAN.md) · [Inputs](Data/README.md) · [Evolution](Evolution/README.md) · [Training](Train/README.md) · [GPU comparison](../../Documentation/Media/Solvers13/README.md) · [Reproduction](Bench/README.md)

## Why the load appears to grow

The [lift audit](Results/Transport.csv) follows grain IDs in a 106 × 128 mm footprint using the last scoop pose processed by each solver. It counts centres above the deck, including grains in flight or over gaps. This differs from material in stable contact. P95 measures the height below which 95% of those centres lie. The height peak for version 13 occurred 50 ms after braking in each lift.

| Lift | Footprint mass at stop | P95 rise by peak | Entered by peak | Left by peak | Net change |
|---|---:|---:|---:|---:|---:|
| 12 slats | 210.36 g | +5.27 mm | 0.00 g | 8.19 g | −8.19 g |
| 21 slats | 358.64 g | +8.80 mm | 1.18 g | 5.93 g | −4.75 g |
| 17 slats, level | 295.59 g | +7.80 mm | 0.02 g | 5.82 g | −5.80 g |

![Height, footprint mass and overlap through the stop](Results/Lift.svg)

A grain contributes to the deep-overlap fraction once if any neighbour overlaps it by more than 10% of their combined radii. The denominator is footprint mass at that instant. All three solver arms used the same bed and command for each setting. Each row is a single run.

| Lift | Compact TRACE at stop | EXAMM - 12 | EXAMM - 13 | Version 13 mean / peak over final 150 ms | Version 13 at +400 ms |
|---|---:|---:|---:|---:|---:|
| 12 slats | 26.11% | 53.08% | 2.47% | 3.89% / 6.69% | 5.31% |
| 21 slats | 72.32% | 71.21% | 18.07% | 19.88% / 24.06% | 11.63% |
| 17 slats, level | 30.95% | 53.33% | 7.68% | 9.81% / 12.51% | 4.25% |

Version 13 met the provisional stop thresholds on the two [development lifts](Results/Automatic.csv). We reserved the [level lift](Results/Level.csv) until after selection. At its stop, compact TRACE carried 88.03 g in the footprint and version 12 carried 70.78 g. Version 13 had 295.59 g there. Greater pickup, more upward motion and a lower overlap percentage can coexist. No physical measurement tells us which load is correct. Overlap can rise again after the stop. Compare the [26 candidate variants](Bench/Study.md) before attributing the effect to one change.

## Did the network get more accurate?

The answer depends on which part we test. The [supported motion fit](Train/README.md) reduced mean case position RMSE from 6.223 to 5.261 mm on 64 held-out DEM patches. The full solver failed a [controlled equal-load comparison](Reference/README.md).

| Four moving cases | Compact TRACE | EXAMM - 12 | EXAMM - 13 |
|---|---:|---:|---:|
| Position RMSE | 4.46 mm | 18.93 mm | 20.96 mm |
| Mass above the deck 100 ms after stopping, from 0.648 g | 0.646 g | 0.525 g | 0.475 g |
| Mean deep-overlap fraction during lift | 4.98% | 10.71% | 1.51% |

Grains in version 13 spread off the rear crossbar before the stop. Departures contributed 94.82% of squared position error at the stop. The symmetric DEM columns stay upright on the solid bar. Real grains have disturbances, and the late stages of some simulated trials may interact with the bed. These results support a new test varying lateral perturbations and openings while keeping the payload fixed. They cannot establish accuracy against physical litter or the authors’ TRACE model.

## Speed and stability

Six interleaved 184-frame strokes on a GeForce RTX 5070 Ti gave **18.53 ms** mean GPU time for version 13. That is **27.31% less** than compact TRACE, **16.16% more** than version 12 and higher than Grain GPU's 12.45 ms. P95 fell just 12.29% versus compact TRACE. [Timings and intervals](../../Documentation/Media/Solvers13/README.md) exclude rendering. We did not measure input-to-display latency or GPU memory bandwidth.

A separate [368-sample replay](Results/Dense.csv) found zero tray intrusions above 1 µm. At [122 aligned instants](Results/Peaks.csv) the average count of pairs overlapping by more than 50% of combined radii fell from 23.62 in version 12 to **3.97**. Compact TRACE averaged 3.95. At frame 42, version 13 still peaked at 343 pairs. The six timed runs had zero at frames 74, 101 and 184. Pair counts do not track individual lifetimes.

[Release and shake checks](Results/Regressions.md) found all 352 standard grains moving within 50 ms and zero stationary detached grains in both withdrawal checks. In the 22-grain column stress test, 24 of 804 remained suspended at 50 ms, matching version 12. The 21-slat lateral pulse moved more remote grains in both directions. Independent measurements are needed to tell whether that response is excessive.

## What remains open

The most useful next experiment is to keep the mass and vertical motion identical while independently varying the rear wall distance, a solid or slotted floor, and small lateral perturbations. Score early sideways drift, crossings of solid faces, retained IDs and rebound together. Follow those tests with a longer free rollout that includes the deployment schedule and release routes. The original plan also proposed per-pass motion attribution, pair lifetimes and measured GPU cost inside selection. These are still open. No result here establishes a 30% gain over the published TRACE benchmark.
