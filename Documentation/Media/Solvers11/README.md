# EXAMM - 11 on the full litter bed

**EXAMM - 11 used 40.88% less GPU time per frame than compact TRACE**, clearing the 30% target in all three repetitions. The reduction reached 21.29% at the 95th percentile. EXAMM - 11 cost 9.25% more on average than EXAMM - 10 DEM, but it ended each timed run without any severe grain overlaps. The models lifted different quantities of material, so timing alone cannot establish a gain in physical accuracy.

![GPU time and geometric checks across 13 solvers](Comparison.svg)

[Mean results](means.csv) · [Individual runs](runs.csv) · [Run order](summary.csv) · [Per-frame timings](frames.csv) · [Raw timestamp queries](host.csv) · [Snapshot measurements](quality.csv)

## The 30% timing target

![Cumulative time savings for the five-way comparison](Target.svg)

[Target calculations](target.csv) · [Cumulative costs](cumulative.csv) · [Recomputation](Target.py)

The target is a 30% reduction in mean GPU milliseconds per frame for the complete 184-frame stroke. The comparison uses compact TRACE in the local DLL. The published TRACE material benchmarks use a different scene and model. Each cumulative point sums measured GPU durations from the first frame through the indicated frame, then compares totals across all three repetitions. A positive number means lower cost. P95 is the mean of the three within-run 95th percentiles. Host time includes submission and waiting for the GPU timestamp results.

| Solver | Mean GPU ms | Range of run means in ms | GPU p95 ms | Host through wait in ms |
|---|---:|---:|---:|---:|
| Grain GPU | 12.07 | 11.82–12.21 | 26.20 | 15.64 |
| Compact TRACE | 25.06 | 25.06–25.07 | 36.23 | 28.73 |
| EXAMM - 9 | 15.06 | 14.92–15.28 | 20.13 | 19.83 |
| EXAMM - 10 DEM | 13.56 | 13.56–13.58 | 29.67 | 18.57 |
| EXAMM - 11 | 14.82 | 14.76–14.90 | 28.52 | 19.20 |

Relative to compact TRACE, EXAMM - 11 saved 18.00% through the end of the lift and 62.96% across the remaining 84 frames. Its cumulative savings first crossed the 30% line at frame 133, during tipping. Including the host wait reduced its overall advantage to 33.16%.

![Cost by phase and observed range of three run means](StrokeTime.svg)

The [phase measurements](phases.csv) put EXAMM - 11 at 25.56 ms per frame during the sweep, against 26.47 ms for EXAMM - 10 and 33.03 ms for compact TRACE. EXAMM - 10 spent less time during the hold and tip. Whiskers show the minimum and maximum of three observed phase means.

## What happens during the stroke

![Coincident stroke samples showing severe overlap and elevated centres](Stroke.svg)

[Matched peaks](peaks.csv) · [All dense observations](dense.csv) · [Every native EXAMM - 11 step](native.csv)

In the timed runs, an average of 14,418 grain centres were above 75 mm at frame 101 for EXAMM - 11, compared with 19,149 for EXAMM - 10 and 8,576 for compact TRACE. This count includes airborne grains. At frame 74, EXAMM - 11 averaged 798 severe overlaps. That is 27.0% fewer than EXAMM - 10. Compact TRACE had zero at that snapshot.

The separate dense capture resolves the intervals between those snapshots. The chart and table use 122 coincident instants, spaced 25 ms apart. A severe pair overlaps by more than half the sum of its radii.

| Solver | Peak severe pairs | Mean severe pairs | Instants with severe pairs | Peak above 75 mm |
|---|---:|---:|---:|---:|
| Grain GPU | 309,738 | 47,395.83 | 104 | 33,806 |
| Compact TRACE | 265 | 3.95 | 14 | 23,109 |
| EXAMM - 9 | 7,782 | 741.58 | 103 | 13,893 |
| EXAMM - 10 DEM | 1,173 | 139.59 | 104 | 32,910 |
| EXAMM - 11 | 1,048 | 96.49 | 48 | 33,081 |

The EXAMM - 11 mean severe count fell 30.9% from EXAMM - 10. Compact TRACE still had much lower overlap counts. Across all 368 requested intervals, the peak reached 1,111 severe pairs for EXAMM - 11 and 1,287 for EXAMM - 10. No solver exceeded 1 µm of tray intrusion in that capture.

A separate run observed every one of EXAMM - 11’s 1,226 native transitions. It reached 1,090 severe pairs at transition 502. Maximum fractional penetration reached 89.1% of the radius sum at transition 559. Severe overlaps returned to zero by the final state. Small differences between independent runs can arise from the ordering of parallel operations.

## Which grains respond to a lateral pulse?

![Mean signed response over the first 100 ms of the pulse](Transmission.svg)

[Paired contrasts](TransmissionTables.md) · [Time series and groups](Transmission.csv) · [Prepared bed and trace hashes](TransmissionInputs.csv)

A 2.5 mm initial rise precedes three fresh branches. The scoop either holds still or moves 9 mm left or right. We compare grain displacement along the same initial transverse axis. The signed response is half the difference between opposite pulses. The two-direction test separately requires a grain to follow each pulse by more than 50 µm relative to the hold.

The first screen keeps only IDs that remained clear of the scoop in every branch and solver through 100 ms, separately for each slat count. The [clearance rule](../../../Approaches/14-EXAMM-11/Bench/README.md) uses a conservative 5 mm margin and the measured relative travel. The table shows mean signed displacement in µm at 100 ms.

| Slats | Matched IDs | Grain GPU | Compact TRACE | EXAMM - 9 | EXAMM - 10 | EXAMM - 11 |
|---|---:|---:|---:|---:|---:|---:|
| 12 | 7,161 | 19.22 | 49.10 | 6.76 | 34.22 | 42.47 |
| 21 | 10,309 | 21.09 | 116.69 | 19.38 | 88.17 | 87.16 |

The EXAMM - 11 response varied sharply with position. Within 12 mm of the centreline, its means were −0.08 µm with 12 slats and 2.28 µm with 21. Requiring clearance through 200 ms changed the selected populations to 1,691 and 9,573 IDs. Their corresponding 100 ms responses were 2.50 and 80.86 µm. A larger overall response can hide weak transmission near the centre.

![Signed motion and two-direction response among the same IDs at both openings](TransmissionBands.svg)

[Matched distribution](TransmissionDistribution.csv)

The second screen fixes the **same 7,064 IDs across both openings** and all five solvers. The EXAMM - 11 median was zero in both settings. For 12 slats, 5,552 IDs showed exactly equal lateral displacement under opposite pulses. For 21 slats, 5,651 did. This allows motion shared by both branches.

| Solver | IDs following both pulses with 12 slats | IDs following both pulses with 21 slats |
|---|---:|---:|
| Grain GPU | 881 | 173 |
| Compact TRACE | 9 | 57 |
| EXAMM - 9 | 0 | 5 |
| EXAMM - 10 DEM | 0 | 3 |
| EXAMM - 11 | 6 | 4 |

These small counts make it difficult to claim broad propagation through the interior. The strongest 71 responses contributed 26.0% of total absolute response with 12 slats and 21.3% with 21. A useful next test would vary pulse direction and strength while recording the first response of each previously stationary grain by distance from a driven boundary.

## Method and scope

The captures used an NVIDIA GeForce RTX 5070 Ti through D3D11. Each full stroke advances 1,850,398 grain IDs from the same prepared bed. The timed capture has 39 runs, 7,176 GPU intervals and 169 full-bed snapshots. The host loads the DLLs directly, including EXAMM - 10 in its DEM configuration. Every solver receives the same tool trajectory and 12-slat geometry. The DLLs choose their internal sampling rates. The reported solver costs exclude drawing and the diagnostic readbacks. Three repetitions show the observed range on this machine.

The dense monitor and the pulse experiment use separate captures with instrumentation. They can reveal violations and compare how the numerical models behave. They provide no laboratory ground truth for the litter material. The pulse cohort changes with solver trajectories, so numbers from earlier four-solver studies can involve different groups of grain IDs.

[Native host, protocol and reproduction](../../../Approaches/14-EXAMM-11/Bench/README.md) · [Timing audit](Plot.py) · [Phase audit](StrokeTime.py)
