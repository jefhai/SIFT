# EXAMM-13 and reconstructed MPM on Sand

These are local D3D11 measurements. The [published Table 5](https://arxiv.org/html/2609.02991v2#S4.T5) used an RTX 4090. The exact timing configuration of the original MPM run remains unverified. All speedups here use local MPM as the baseline.

![Local timing and position error](Timing.svg)

[Summary](summary.csv) · [Five passes](passes.csv) · [Individual scenes](scenes.csv) · [Timing flags](outliers.csv) · [Source digests](sources.csv)

## Synchronized wall time

Pass zero warms up on scenes 1 and 2 only. Each measured pass runs scenes 3 through the last ID, then 1 and 2. The primary subset excludes the two warmup IDs in each dimension. The full split uses all measured IDs. Both summaries exclude the actual warmup observations.

| Split | Dataset | Method | ms per prediction | s per trajectory | Speedup over local MPM |
|---|---|---|---:|---:|---:|
| primary | 2D · 28 | MPM reconstruction | 1.1836 ± 0.0204 | 0.3551 ± 0.0061 | 1.000 ± 0.000× |
| primary | 2D · 28 | EXAMM-13 | 0.3982 ± 0.0035 | 0.1195 ± 0.0011 | 2.973 ± 0.053× |
| primary | 3D · 98 | MPM reconstruction | 1.8185 ± 0.6034 | 0.5456 ± 0.1810 | 1.000 ± 0.000× |
| primary | 3D · 98 | EXAMM-13 | 0.4760 ± 0.0020 | 0.1428 ± 0.0006 | 3.822 ± 1.275× |
| full | 2D · 30 | MPM reconstruction | 1.1878 ± 0.0197 | 0.3564 ± 0.0059 | 1.000 ± 0.000× |
| full | 2D · 30 | EXAMM-13 | 0.3980 ± 0.0034 | 0.1194 ± 0.0010 | 2.985 ± 0.052× |
| full | 3D · 100 | MPM reconstruction | 1.8184 ± 0.6060 | 0.5455 ± 0.1818 | 1.000 ± 0.000× |
| full | 3D · 100 | EXAMM-13 | 0.4763 ± 0.0019 | 0.1429 ± 0.0006 | 3.820 ± 1.278× |

Each cell gives the mean and population standard deviation across five passes. Within a pass every scene has equal weight. For each speedup, divide the MPM pass mean by the corresponding model pass mean, then summarize the five ratios. A value below 1× means the model took longer. Each trajectory has 300 predictions. Per-prediction time is the trajectory total divided by 300.

The wall interval includes reset, simulation, a blocking readback of the complete forecast and a host copy. It excludes solver construction, input loading, error scoring and rendering. Device timestamps enclose simulation only. The table below also reports spread across scene means, which measures variation with the initial conditions separately from variation across passes.

## Device time and scene variation

| Split | Dataset | Method | GPU ms per prediction | GPU speedup | Wall SD across scenes, ms | GPU SD across scenes, ms |
|---|---|---|---:|---:|---:|---:|
| primary | 2D | MPM reconstruction | 1.1492 ± 0.0198 | 1.000 ± 0.000× | 0.0900 | 0.0889 |
| primary | 2D | EXAMM-13 | 0.0755 ± 0.0003 | 15.230 ± 0.308× | 0.0125 | 0.0055 |
| primary | 3D | MPM reconstruction | 1.7145 ± 0.6086 | 1.000 ± 0.000× | 0.3413 | 0.3416 |
| primary | 3D | EXAMM-13 | 0.1509 ± 0.0005 | 11.351 ± 3.981× | 0.0149 | 0.0080 |
| full | 2D | MPM reconstruction | 1.1540 ± 0.0191 | 1.000 ± 0.000× | 0.0884 | 0.0877 |
| full | 2D | EXAMM-13 | 0.0757 ± 0.0003 | 15.239 ± 0.307× | 0.0121 | 0.0054 |
| full | 3D | MPM reconstruction | 1.7144 ± 0.6112 | 1.000 ± 0.000× | 0.3383 | 0.3386 |
| full | 3D | EXAMM-13 | 0.1509 ± 0.0005 | 11.349 ± 3.999× | 0.0149 | 0.0079 |

We flagged 191 timing values below half or above twice the same method and scene’s median for that clock. Every measured observation remains in the tables. The two clocks can flag the same run.

## Accuracy and excursions

| Split | Dataset | Method | Seeded RMSE | Future RMSE | Published TRACE | Change vs TRACE | Outside observations | Affected scenes |
|---|---|---|---:|---:|---:|---:|---:|---:|
| primary | 2D | MPM reconstruction | 0.03818 | 0.03830 | 0.09313 | -59.01% | 0 / 52,354,500 | 0 / 28 |
| primary | 2D | EXAMM-13 | 0.24138 | 0.24218 | 0.09313 | +159.18% | 0 / 52,354,500 | 0 / 28 |
| primary | 3D | MPM reconstruction | 0.02460 | 0.02468 | 0.09940 | -75.25% | 0 / 1,462,711,500 | 0 / 98 |
| primary | 3D | EXAMM-13 | 0.19927 | 0.19993 | 0.09940 | +100.47% | 0 / 1,462,711,500 | 0 / 98 |
| full | 2D | MPM reconstruction | 0.03820 | 0.03833 | 0.09326 | -59.04% | 0 / 57,156,000 | 0 / 30 |
| full | 2D | EXAMM-13 | 0.24014 | 0.24094 | 0.09326 | +157.49% | 0 / 57,156,000 | 0 / 30 |
| full | 3D | MPM reconstruction | 0.02434 | 0.02442 | 0.09891 | -75.39% | 0 / 1,495,035,000 | 0 / 100 |
| full | 3D | EXAMM-13 | 0.19890 | 0.19957 | 0.09891 | +101.10% | 0 / 1,495,035,000 | 0 / 100 |

At each predicted state the score is the square root of the mean squared Euclidean position error over particles, in dataset coordinate units. The future score averages 300 states. The seeded score includes the initial known position at zero error, giving 301 states. Positive change means higher seeded error than the mean of the matching rounded TRACE results in [Table A.3](https://arxiv.org/html/2609.02991v2#A1.T3) or [Table A.4](https://arxiv.org/html/2609.02991v2#A1.T4). This comparison uses published values without running TRACE locally.

An outside observation counts a particle centre beyond any box face by more than 0.00001 coordinate units at one predicted frame. Counts accumulate across all five measured repetitions and can include the same ID many times. A scene is affected if any repetition crosses that threshold. This diagnostic does not count pair overlap or crossings between recorded states.

## Interleaved timing checks

Each audit pairs the two solvers within each scene. Odd IDs start with MPM and even IDs start with EXAMM-13. Each audit is one pass. The second also runs three untimed predictions on each new device and resets its state before timing. The ratio divides the two mean wall times. [Paired](paired.csv) · [Paired with device warmup](warm.csv)

| Device | Split | Dataset | Method | Wall ms/frame | Wall s/trajectory | GPU ms/frame | vs MPM | Seeded RMSE |
|---|---|---|---|---:|---:|---:|---:|---:|
| Fresh | primary | 2D | MPM reconstruction | 0.5285 | 0.1585 | 0.4767 | 1.000× | 0.03818 |
| Fresh | primary | 2D | EXAMM-13 | 0.3977 | 0.1193 | 0.0748 | 1.329× | 0.24177 |
| Fresh | full | 2D | MPM reconstruction | 0.5285 | 0.1586 | 0.4776 | 1.000× | 0.03820 |
| Fresh | full | 2D | EXAMM-13 | 0.3971 | 0.1191 | 0.0751 | 1.331× | 0.24049 |
| Fresh | primary | 3D | MPM reconstruction | 1.4121 | 0.4236 | 1.3069 | 1.000× | 0.02460 |
| Fresh | primary | 3D | EXAMM-13 | 0.4761 | 0.1428 | 0.1512 | 2.966× | 0.19927 |
| Fresh | full | 3D | MPM reconstruction | 1.4124 | 0.4237 | 1.3071 | 1.000× | 0.02434 |
| Fresh | full | 3D | EXAMM-13 | 0.4762 | 0.1429 | 0.1512 | 2.966× | 0.19891 |
| Warmed | primary | 2D | MPM reconstruction | 0.4820 | 0.1446 | 0.4761 | 1.000× | 0.03818 |
| Warmed | primary | 2D | EXAMM-13 | 0.0791 | 0.0237 | 0.0748 | 6.091× | 0.24202 |
| Warmed | full | 2D | MPM reconstruction | 0.4828 | 0.1448 | 0.4770 | 1.000× | 0.03820 |
| Warmed | full | 2D | EXAMM-13 | 0.0794 | 0.0238 | 0.0750 | 6.080× | 0.24057 |
| Warmed | primary | 3D | MPM reconstruction | 1.3257 | 0.3977 | 1.3078 | 1.000× | 0.02460 |
| Warmed | primary | 3D | EXAMM-13 | 0.1662 | 0.0499 | 0.1512 | 7.976× | 0.19927 |
| Warmed | full | 3D | MPM reconstruction | 1.3259 | 0.3978 | 1.3080 | 1.000× | 0.02434 |
| Warmed | full | 3D | EXAMM-13 | 0.1662 | 0.0499 | 0.1512 | 7.976× | 0.19890 |
