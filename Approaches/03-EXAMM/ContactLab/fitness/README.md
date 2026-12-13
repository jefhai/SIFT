# Does collision-aware selection improve EXAMM?

**Our six searches produced fewer energy gains during impacts, but the networks still struggled to hold a resting contact.** Three searches ranked networks on force error alone. Another three used the same starting seeds and added penalties for energy errors, peak penetration error, unstable exits and GPU time. Each trained 1,000 candidates. The selection rule changed which candidates survived during evolution.

[Interactive comparison](results/Comparison.html) · [Scoring and reproduction](Methods.md) · [Related work and proposed paper](Literature.md) · [Candidate audit](results/audit.json)

## Results on unseen collisions

Each finalist ran on the same 128 free collisions. The 128 cases represent 64 independent configurations with mirrored lateral motion. Counts below cover three winners per group. Means give each seed equal weight. The 384 evaluations in a column reuse the same 128 impacts.

| Test | Force-only selection | Physics and GPU selection |
|---|---:|---:|
| Impacts that separated | 384 / 384 | 384 / 384 |
| Exit energy greater than incoming energy | 32 / 384 | **11 / 384** |
| Largest exit / incoming energy ratio | 2.962 | **1.504** |
| Mean energy loss score ↓ | 0.197 | **0.113** |
| Mean relative peak overlap loss ↓ | **0.118** | 0.129 |
| Mean exit stability loss ↓ | 0.321 | **0.282** |
| Mean outgoing velocity error | 0.0296 m/s | **0.0273 m/s** |
| Mean outgoing spin error | 69.65 rad/s | **63.84 rad/s** |
| Mean normal / shear force error on prescribed tests | **0.365 / 0.666 mN** | 0.483 / 0.706 mN |
| GPU time for 131,072 resident pairs | **4.81 µs** | 5.93 µs |
| GPU state per contact | **17.3 B** | 25.3 B |
| Sustained contacts meeting settling criteria | **48 / 144** | 46 / 144 |

The mean energy score improved by 43% and exit stability loss by 12%. The overlap loss increased by 9%, and GPU inference cost increased by 23%. The GPU measurement is the mean of three finalists' median kernel times on one RTX 5070 Ti. There is no demonstrated speedup for the full simulation. [Per-model results](results/heldout.csv) · [Individual impacts](results/impacts.csv) · [Timing and friction violations](results/timing.csv) · [Group statistics](results/comparison.json)

### How much depends on the starting seed?

| Seed | Force winner | Physics winner | Energy gains, force → physics | Peak overlap loss, force → physics | GPU µs, force → physics |
|---|---|---|---:|---:|---:|
| 3037 | [867](results/force-3037/Model.h) | [639](results/physics-3037/Model.h) | 25 → 6 | 0.148 → 0.131 | 4.32 → 6.92 |
| 5167 | [957](results/force-5167/Model.h) | [882](results/physics-5167/Model.h) | 0 → 1 | 0.108 → 0.129 | 5.10 → 5.02 |
| 7919 | [924](results/force-7919/Model.h) | [750](results/physics-7919/Model.h) | 7 → 4 | 0.099 → 0.127 | 5.01 → 5.86 |

Seed 3037 accounts for **19 of the 21 fewer energy gains**. The other two pairs together improved from seven to five. Every physics winner had lower exit stability loss than its paired force winner. A small number of seeds limits generalization.

The lowest validation score in the physics group came from **genome 882**. Its 95 saved parameters and 16 bytes of GPU state per pair gave 5.015 µs per batch. On the fresh impacts, it gained energy once, by 2.90% at worst. On the earlier impact suite its largest energy gain was 22.62%. The force-only validation winner, genome 957, had no energy gains on the fresh suite. The separately trained fixed GRU also remains competitive, with two energy gains in 128 fresh impacts and a lower exit stability loss than any new winner. See [the original experiments](../README.md).

### Why these force models stay experimental

We also applied 48 sustained loads to each frozen model for 8,000 steps each, independently of training. Only 46 of 144 physics-selected runs met all settling criteria. Genome 882 settled in 15 of 48. The simple analytical spring and damper settled in 48 of 48. Completing every run without a numerical failure did not guarantee an accurate equilibrium. See [test design](Sustained.md) and [all trajectories' diagnostics](results/sustained.csv).

These are synthetic two-grain experiments at 2 µs per step. The full-bed solver uses a different contact method and a 1/480 s step. The shipped [EXAMM scene](../../README.md) continues to use its learned scoop-occupancy forecast for extra GPU projections. No unvalidated learned forces are applied to the full bed.

## What changed during evolution

[Search.cpp](Search.cpp) fits the weights using force data, runs twelve closed-loop validation impacts, compiles an individual GPU shader and measures actual execution time before inserting each genome. A memoryless model is eligible. Both searches use the same numerical parity check. Detailed formulas and the chosen weights are in [Methods.md](Methods.md) and [Physics.md](Physics.md).

- The six searches took 252.4 seconds combined, including training, CPU rollouts and GPU measurements. Results include all 6,000 trained candidates, 72,000 validation collision simulations and six frozen winners. [Search log](results/summary.csv) · [Input hashes](results/inputs.csv)
- All three paired searches had identical first batches apart from hardware timings and scoring. The best genome IDs diverged by candidates 51, 9 and 5 respectively. Independent verification recovered every recorded ranking score and running champion. Two candidates exceeded the CPU–GPU parity limit and received a prohibitive score. The largest test discrepancy across all six winners was below 0.000001 in scaled force units.
- Removing only the GPU term while holding the observed candidates fixed changed the top ranking for two of the three physics searches. Removing only the penetration term changed it for one. This confirms that the costs can influence ranking. A separate search omitting a term could produce different candidates. [Sensitivity results](results/sensitivity.csv)
- All six exported standalone C++ headers reproduced the saved force errors and collision outcomes. Run `clang++.exe -std=c++17 -O3 -static CheckExports.cpp -o CheckExports.exe` here followed by `./CheckExports.exe` to repeat this check. The upstream parity check also covered both earlier models. [Parity](results/parity.txt) · [Physics regression](results/regression.txt)

## Next experiment

The strongest failure is static loading. Add a **separate training and validation set of sustained contacts**, include equilibrium and reopening errors in selection, and keep new untouched loads for the final test. Compare with an analytical normal force plus bounded learned shear memory under matched GPU budgets. Expand the number of seeds before drawing a general conclusion. The [literature review](Literature.md) locates the study among related work and explains why a priority claim would be premature.
