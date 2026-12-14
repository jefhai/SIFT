# EXAMM - 12 on the full litter bed

**EXAMM - 12 used 38.45% less mean GPU time than compact TRACE** across the 184-frame scoop stroke. All three runs cleared the 30% target. Compared with EXAMM - 11, average GPU cost rose 6.42% while the severe overlap count at the end of the sweep fell 90.41%. Those measurements cover one tool trajectory on one machine.

![Mean GPU time, tail latency and geometric checks for 14 GPU scenes](Comparison.svg)

[Mean results](means.csv) · [Individual runs](runs.csv) · [Run order](summary.csv) · [Frame times](frames.csv) · [GPU ticks](host.csv) · [Snapshot geometry](quality.csv)

## Where the timing advantage appears

![Cumulative time saved against compact TRACE over the entire stroke](Target.svg)

[Target calculation](target.csv) · [Cumulative measurements](cumulative.csv) · [Audit code](Target.py)

The goal is a 30% reduction in average GPU milliseconds per frame against the local compact TRACE DLL. This comparison uses the litter bed. Results on the published TRACE material benchmarks require a separate experiment. Each point compares the cumulative GPU cost from frame 1 through that frame across all three runs.

| Solver | GPU mean in ms | Range of run means in ms | GPU p95 in ms | Host through wait in ms |
|---|---:|---:|---:|---:|
| Grain GPU | 12.18 | 11.80–12.79 | 26.11 | 15.92 |
| Compact TRACE | 25.37 | 24.78–26.26 | 37.70 | 29.80 |
| EXAMM - 10 DEM | 13.52 | 13.39–13.70 | 29.22 | 18.47 |
| EXAMM - 11 | 14.68 | 14.58–14.83 | 28.56 | 19.56 |
| EXAMM - 12 | 15.62 | 15.49–15.79 | 28.77 | 20.97 |

The EXAMM - 12 mean was below the 17.76 ms target in all three runs. Matching equal repeat numbers gave savings from 37.18% to 39.86%. Its p95 reduction was 23.68%. The change in host time through the query wait was 29.65%. Both of those additional measures fell short of 30%.

![GPU cost during each part of the scoop stroke](StrokeTime.svg)

The [phase measurements](phases.csv) show why the cost depends on the motion being tested. EXAMM - 12 saved 18.20% against compact TRACE through the end of the lift. It saved 58.23% over the remaining 84 frames. Cumulative savings first reached the target at frame 139, during tipping. The sweep took 25.49 ms per frame for EXAMM - 12 and 25.31 ms for EXAMM - 11. The lift took 23.85 and 21.46 ms respectively. The whiskers show the observed range of the three phase means.

## Penetration during the stroke

A severe overlap is a pair whose penetration exceeds half the sum of the grain radii. At the end of the sweep in the timed runs, EXAMM - 12 averaged 79 severe pairs, EXAMM - 11 averaged 824 and compact TRACE had zero. At frame 101, an average of 15,853 centres were above 75 mm for EXAMM - 12, against 14,438 for EXAMM - 11 and 8,581 for compact TRACE. Airborne grains count toward this measure. No severe pair remained in the final frame of any timed EXAMM - 12 run.

![Severe overlaps and elevated grain centres at matched instants](Stroke.svg)

[Matched peaks](peaks.csv) · [All dense observations](dense.csv) · [Native EXAMM - 12 transitions](native.csv)

A separate instrumented stroke resolved the motion between snapshots. The chart and table use 122 instants spaced 25 ms apart at which all five solvers reached the same simulated time.

| Solver | Peak severe pairs | Mean severe pairs | Instants with severe pairs | Peak centres above 75 mm |
|---|---:|---:|---:|---:|
| Grain GPU | 310,225 | 47,399.46 | 104 | 33,783 |
| Compact TRACE | 246 | 3.95 | 14 | 23,118 |
| EXAMM - 10 DEM | 1,147 | 141.89 | 104 | 33,125 |
| EXAMM - 11 | 1,041 | 94.67 | 48 | 32,971 |
| EXAMM - 12 | 350 | 23.62 | 96 | 37,126 |

Mean severe overlap count fell 75.05% from EXAMM - 11. Compact TRACE still produced fewer severe pairs. EXAMM - 12 reached its peak at frame 42, when lowering ended. The count stayed at one from observation 223 through 368. This explains why the new solver registered more nonzero observations despite a lower mean. The monitor records counts and cannot establish whether a particular pair remained trapped. None of the five runs had tray intrusions greater than 1 µm.

Another EXAMM - 12 run checked all 1,226 native transitions at 400 Hz. Its severe count peaked at 356 on transition 280 and ended at one. Its worst fractional penetration reached 88.6% of the radius sum on transition 560. The final state therefore differed slightly across the independent runs.

## Response to opposing scoop pulses

![Signed response across the two slat settings and by initial grain height](Transmission.svg)

[Paired contrasts](TransmissionTables.md) · [Time series](Transmission.csv) · [Seed and recording hashes](TransmissionInputs.csv)

A short upward motion precedes three independent branches. The scoop holds still, translates 9 mm to one side or translates 9 mm to the other. The signed response is half the difference in transverse displacement between opposite pulses. A positive value follows the drive. The [geometric screen](../../../Approaches/15-EXAMM-12/Bench/README.md) retains only IDs clear of the scoop throughout all relevant branches and solvers. It uses a conservative 5 mm margin plus half the relative travel during each interval.

The first comparison matches IDs across the five solvers for each slat count. Entries show mean signed response in µm after 100 ms.

| Slats | Shared IDs | Grain GPU | Compact TRACE | EXAMM - 10 | EXAMM - 11 | EXAMM - 12 |
|---|---:|---:|---:|---:|---:|---:|
| 12 | 6,861 | 19.96 | 47.49 | 34.21 | 39.49 | 201.02 |
| 21 | 9,980 | 20.84 | 119.06 | 88.15 | 85.20 | 343.25 |

For EXAMM - 12, the corresponding means within 12 mm of the scoop centreline were 32.26 and 66.21 µm. The response was stronger away from the centre. Requiring clearance through 200 ms changes which IDs qualify. With 12 slats, 1,098 IDs remained and their response at 100 ms averaged 21.96 µm. With 21 slats, 8,716 remained and the mean was 308.29 µm. The sensitivity to selection is particularly strong in the wider openings.

![Distribution on the same interior grain IDs for both openings](TransmissionBands.svg)

[Matched distribution](TransmissionDistribution.csv)

A second comparison keeps the **same 6,780 interior IDs across both openings** and every solver. The two-direction test asks whether each ID moves with the positive and negative pulses, in each case by more than 50 µm relative to the hold. The signed mean alone could be high even if a grain moved in only one branch.

| Solver | IDs passing with 12 slats | IDs passing with 21 slats |
|---|---:|---:|
| Grain GPU | 841 | 158 |
| Compact TRACE | 6 | 47 |
| EXAMM - 10 DEM | 0 | 1 |
| EXAMM - 11 | 1 | 1 |
| EXAMM - 12 | 213 | 687 |

For this fixed group, EXAMM - 12 passed both directions for 3.14% of IDs in the 12-slat basket and 10.13% in the 21-slat basket. Its signed means were 198.88 and 291.79 µm. Its medians were much lower at zero and 2.83 µm. A total of 3,833 and 2,274 IDs respectively showed the same displacement under opposite pulses. That count can include motion shared by the two branches.

![Counts of grain IDs responding in both directions across seven minimum displacements](Sensitivity.svg)

[Two-direction counts](Bidirectional.csv) · [Threshold checks](../../../Approaches/15-EXAMM-12/Bench/Sensitivity.py)

The EXAMM - 12 increase over EXAMM - 11 persisted at every threshold from 1 to 250 µm in both baskets. At the strictest setting, 127 and 386 IDs still followed both directions. For the same groups, compact TRACE had 1 and 5. These results show stronger transmission of the imposed motion. Without measured physical targets, the model could also be transmitting too much motion. An independent check would compare the timing and attenuation of individual responses against controlled reference trajectories at several drive strengths.

## Measurement limits

The native hosts exercised 1,850,398 original grain IDs on an NVIDIA GeForce RTX 5070 Ti through D3D11. The timed comparison included 42 runs, 7,728 frame intervals and 182 snapshots. It used the same 12-slat stroke in all 14 GPU scenes. EXAMM - 10 used its DEM branch. The 400 Hz solvers reported 1,226 transitions per stroke. GPU timings exclude drawing, initialization and diagnostic readback. P95 is the mean of the three within-run 95th percentiles. Host time covers CPU submission through the wait for the GPU query. Three observations per solver give limited evidence about variability across sessions.

Dense monitoring and pulse tests ran separately from timing. Parallel contact ordering can vary from run to run. The pulse cohort also depends on each solver’s trajectory. Counts from earlier studies can refer to different grain IDs. The tests compare numerical behaviour and reveal geometric faults. They do not establish agreement with real litter.

[Protocol and reproduction](../../../Approaches/15-EXAMM-12/Bench/README.md) · [Adapter and hosts](Capture.csv) · [Asset hashes](Assets.csv) · [Timing checks](Plot.py) · [Phase checks](StrokeTime.py)
