# What EXAMM - 6 achieved

[Explore the Sand results](Sand/Report.html) · [Explore the litter trials](GPU/Report.html) · [Training and control experiments](../Evolution/README.md)

**The hybrid material-point solver cleared the 30% accuracy target on both Sand tests. Most of the improvement came from the analytical interior.** The evolved wall response contributed a smaller improvement on continuous rollouts and a small regression on short ones. The full-bed solver missed its separate performance and compression targets.

## 1 · Published TRACE test scenes

The primary target here is at least 30% lower **mean position RMSE over 300 predicted steps** in each dimension. We used all 30 2D scenes and 100 3D scenes in [TRACE v2, Appendix A](https://arxiv.org/html/2609.02991v2#A1), verified the test objects and checked the ordered particle counts. Every run receives two seed states. Short tests use 15 independent 20-step windows on each 2D trajectory. Long tests run freely for 0.75 s. The comparator uses the published single-run appendix, which differs from the multi-seed averages in Table 4.

| Metric | Published TRACE | First particle model | MPM with unit gains | MPM with EXAMM | Error reduction vs TRACE |
|---|---:|---:|---:|---:|---:|
| 2D long mean RMSE | 0.09330 | 0.14967 | 0.03770 | **0.03680** | 60.56% |
| 2D short mean RMSE | 0.00420 | 0.00971 | 0.002063 | **0.002068** | 50.76% |
| 2D final mean RMSE | 0.11750 | 0.17390 | 0.04568 | **0.04491** | 61.78% |
| 2D mean deposit error | 0.07850 | 0.37541 | 0.03078 | **0.03037** | 61.31% |
| 3D long mean RMSE | 0.09890 | 0.13284 | 0.02423 | **0.02379** | 75.95% |
| 3D final mean RMSE | 0.11130 | 0.16536 | 0.03005 | **0.02961** | 73.40% |
| 3D median peak KE ratio | 0.992 | 1.00104 | 1.000004 | 1.000004 | Ideal is 1 |

[First attempt](Sand/Paper.json) · [Its control](Sand/Control.json) · [CPU material-point results](Sand/Continuum.json) · [Matched CPU control](Sand/ContinuumControl.json) · [Hardware replay](Sand/SandGPU.json)

These columns use the CPU versions so both models have matched controls. The time-averaged gates were 0.06531 and 0.06923. The hybrid also clears 70% of the multi-seed Table 4 means, 0.0770 and 0.0679. We did not train multiple full Sand models. The short-window starting-state convention is uncertain. Including it would lower our score slightly. The authors' precise 3D deposit projection could not be verified, so we omit it. See [measurement definitions](../Paper/README.md).

### How much came from the neural network?

For each comparison we resampled whole trajectories in matched pairs 20,000 times. These percentile intervals capture variation across scenes conditional on the frozen parameters. They do not include repeated training. Counts conservatively allow for rounding in the appendix. [Full paired results](Sand/paired.json)

| Protocol | Lower error than TRACE | At least 30% lower | Lower error than unit gains | Mean reduction vs unit gains, 95% interval |
|---|---:|---:|---:|---:|
| 2D long | 30 / 30 | 29 / 30 | 22 / 30 | 2.40% [1.46%, 3.48%] |
| 3D long | 100 / 100 | 100 / 100 | 76 / 100 | 1.83% [1.39%, 2.29%] |
| 2D short | 30 / 30 | 27 / 30 | 7 / 30 | −0.26% [−0.43%, −0.11%] |

The first approximation treated material samples as discrete spheres and missed both goals. The follow-up uses a model in the same physical family as the reference data generator. We inferred its material and grid from [training prefixes](../Data/Calibration/Material.md), and fixed 25 microsteps per recorded interval to follow the estimated clock. [Sensitivity results](material.csv) show that fewer steps can fit some training scenes better. The first attempt's aggregate outcome was known when the follow-up was designed. Treat this as an exploratory comparison.

Both variants use the same two-output wall model trained on plate contacts. Its role in the second solver is limited to wall friction and restitution. The matched control also exceeds the 30% threshold. These tests support the hybrid's trajectory accuracy. They do not establish architectural superiority of EXAMM or a benefit from recurrent memory. The original paper weights were not run in this benchmark.

### Device replay

[2D data](Sand/SandGPU-2/summary.json) · [3D data](Sand/SandGPU-3/summary.json) · [3D graph counts](Sand/SandGPU-3/trajectories.csv) · [Short windows](Sand/SandGPU-2-short/summary.json)

On one RTX 5070 Ti, the hybrid averaged **0.490 ms per 2D step** and **1.322 ms per 3D step** using Direct3D timestamps. The two GPU means for long-rollout RMSE were 0.0367996 and 0.0237864. Maximum per-scene differences in that statistic from the CPU runs were 0.0000171 and 0.0000016 or less. The measurements cover three warm-up steps followed by a reset and one timed rollout per scene. GPU time excludes initial upload, output readback, scoring and process overhead. Some CPU control runs were concurrent. The authors report 12.01 and 107.63 ms for TRACE on an RTX 4090 with their own implementation and timing boundaries in [Table 5](https://arxiv.org/html/2609.02991v2#S4). A head-to-head speedup would require both implementations on the same device under one timing harness.

The 3D tests cover 4,975–19,762 points. GPU time increased by 0.0604 ms per additional thousand particles over that range with a fitted intercept of 0.720 ms and R² of 0.740. The correlation of error with size was 0.142. The median predicted/reference final graph edge ratio was 1.0106, versus 1.025 reported for TRACE in Figure 13. These are proximity edges. Physical grain contact cannot be inferred directly from them.

| 3D step | 0 | 75 | 150 | 225 | 300 |
|---|---:|---:|---:|---:|---:|
| Median undirected edges per point, reference | 7.343 | 6.655 | 7.039 | 7.116 | 7.129 |
| Median undirected edges per point, prediction | 7.343 | 6.855 | 7.171 | 7.240 | 7.239 |

At the last step the median normalized 3D kinetic energy was 0.0000144 versus 0.0000141 in the reference. The slight excess in edge density during spreading is worth tracking alongside final shape.

## 2 · Full simulation with 1,850,398 grains

These results compare the installed DLLs over the same three recorded scoop strokes on the RTX 5070 Ti. The comparator here is Sift's **compact TRACE Auto**, a different model and task. Each value averages two 220-frame runs in reverse order. Times cover a simulated 1/60 s of physics. Lower is better. No history overflow occurred.

| Stroke | EXAMM - 6 | EXAMM - 5 | Compact TRACE | Time saved vs TRACE | Dig p99 overlap, E6 / TRACE | Grains above 75 mm at lift, E6 / TRACE |
|---|---:|---:|---:|---:|---:|---:|
| Straight, 12 slats | 21.49 ms | 20.96 ms | 25.26 ms | 14.93% | 339 / 214 µm | 3,448 / 9,200 |
| Tilt, 7 slats | 25.04 ms | 25.49 ms | 28.97 ms | 13.59% | 440 / 290 µm | 2,290 / 5,711 |
| Arc, 17 slats | 26.03 ms | 27.30 ms | 30.49 ms | 14.65% | 332 / 304 µm | 8,170 / 22,564 |

None reached 30%. Two repeats are insufficient for a formal time pass. Disabling local substeps raised the severe overlap count on the straight dig from about 236 to 7,933. On the same stroke the analytical control averaged 297 severe pairs. The learned model regressed slightly on the arc versus the analytical control. Overall it lifted fewer grains than EXAMM - 5. High throughput on the Sand cases does not carry over to the discrete litter solver.

[Kernel checks](kernel.txt) passed 56 load cases. Two of 144 isolated pairs were still approaching after the measured step. None gained kinetic energy. [Hardware probes](GPU/probes.txt) verified zero sideways acceleration in free fall, four stationary holds and release downhill. [The Unity cycle](player.csv) passed all nine scenes and seven reloads. EXAMM - 6 returned to 25.32 mm mean height after reset and reload. The tests cannot establish fidelity to a particular brand of litter.

## Next experiment

Keep this solver as a teacher. On Sand **training** scenes, evolve a recurrent update for the internal stress and plastic dilation that allows fewer grid transfers per frame. Compare it against a fixed recurrent cell, a stateless model and identical low-step analytical physics. Select on validation, lock the weights and the GPU budget, then run the paper tests. Retain the independent tool-motion tests because stationary boxes do not exercise a moving scoop.
