# EXAMM - 11 · Sand transfer

**Relay reduced mean 300-step position error against EXAMM - 10 Hybrid by 38.9% in 2D and 50.3% in 3D.** The 2D reset benchmark was slightly worse. Both long-horizon errors remain above the published TRACE means. These are simulation-to-simulation transfer results. They do not measure real litter or the full-bed runtime.

![Mean trajectory error on matched public test cases](Results/Rollout.svg)

## What changed

Relay keeps one self-recurrent node from the evolved [Hybrid graph](../../13-EXAMM-10/Train/Hybrid/motion.json), its 20 input activations and the fitted displacement-persistence and vertical-bias coefficients. It replaces the remaining decoder and both activity decisions with two always-evaluated rounds of learned vector messages. Separate sets of twelve parameters were fitted for 2D and 3D. The [method and reproduction notes](Method.md) describe the restricted parameterization, training budget and split checks. This offline CPU model is independent of the EXAMM - 11 real-time bed solver.

## Frozen public evaluation

The evaluator predicts 300 steps from two recorded positions, with 2.5 ms per step. All 30 Sand and 100 Sand-3D test trajectories are included. [The original scorer](../../09-EXAMM-6/Paper/metrics.py) averages particle-vector position RMSE across steps and then across trajectories. Its rollout average includes the shared zero-error seed. Velocity is the backward position difference divided by 0.0025 s. Its RMSE uses the 300 future intervals. Each trajectory carries equal weight.

| Dimension | RMSE | Hybrid | Relay | Lower in | Reduction with 95% interval |
| --- | --- | ---: | ---: | ---: | ---: |
| 2D | Mean position (m) | 0.24188 | 0.14770 | 30/30 | 38.9% [33.4, 44.2] |
| 2D | Final position (m) | 0.28101 | 0.18615 | 28/30 | 33.8% [25.9, 41.2] |
| 2D | Mean velocity (m/s) | 1.10724 | 0.95212 | 22/30 | 14.0% [7.9, 19.4] |
| 3D | Mean position (m) | 0.22897 | 0.11373 | 100/100 | 50.3% [48.1, 52.4] |
| 3D | Final position (m) | 0.28387 | 0.14147 | 98/100 | 50.2% [46.4, 53.6] |
| 3D | Mean velocity (m/s) | 0.68861 | 0.65734 | 49/100 | 4.5% [1.3, 7.6] |

Mean position RMSE fell in every trajectory. Velocity improvements were less consistent. In 3D the mean velocity error fell even though only 49 of 100 scenes improved. **Final-interval velocity error increased** from 0.3691 to 0.4069 m/s in 2D and from 0.1337 to 0.1542 m/s in 3D. Both confidence intervals for the final velocity change include zero.

Reductions are relative to Hybrid. Intervals use 10,000 matched trajectory resamples with replacement and random seed 82051. They condition on these trained models. [Paired results](Results/paired.csv) include final errors and energy metrics. The previous [published test archive](../../13-EXAMM-10/Paper/Results/Hybrid) contains position scores. [Baseline.py](Baseline.py) recovers [velocity errors](Results/hybrid-velocity.csv) by replaying its unchanged binary, matching trajectories by scene index and particle count and matching the archived position mean to within 10⁻⁶ m. No baseline trajectory feeds the fitting process.

On 15 independent 20-step windows per 2D trajectory, the mean position error rose from 0.007900 to 0.008138 m. None of the 1,034,794 predicted particle IDs left the coordinate box during long rollouts. No ID ended with bitwise-identical consecutive positions. This removes the extreme freezing symptom on this benchmark. It cannot rule out residual jitter or weak settling.

### Comparison with the research target

The [TRACE paper, tables A.3 and A.4](https://arxiv.org/html/2609.02991v2) reports rounded position errors of 0.0933 m on Sand and 0.0989 m on Sand-3D. The targets for 30% lower error are 0.06531 and 0.06923 m. Relay achieved 0.14770 and 0.11373 m. Neither target was met. This comparison uses published means and provides no evidence about execution speed.

## How much did the evolved path contribute?

The [post-selection validation check](Results/ablation.csv) disables either the self-loop or the entire recurrent node’s contribution while keeping all fitted decoder gains fixed. Each value averages 300 future steps on the same reserved trajectories used for selection. The validation split has 10 scenes in 2D and only three in 3D.

| Dimension | Intact | Zero self-loop | Zero path gain |
| --- | ---: | ---: | ---: |
| 2D | 0.15653 m | 0.15745 m | 0.15676 m |
| 3D | 0.12951 m | 0.12984 m | 0.13114 m |

The intact path had a small advantage here. The fitted modulation gain was only 0.00059 in 2D and 0.1833 in 3D. The large public improvement over Hybrid therefore cannot be attributed to the recurrent node alone. Message design, training horizon, removal of the gates and dimension-specific fitting changed together. The earlier Hybrid diagnosis used a subset of these same public test scenes. The new training and validation selector never read those records, but a fresh hidden benchmark would strengthen the evidence.

## Artifacts

- The [2D](Results/trajectories2.csv) and [3D](Results/trajectories3.csv) trajectory records preserve each scene’s errors. The [2D curves](Results/curves2.csv) and [3D curves](Results/curves3.csv) cover all predicted intervals.
- The [2D](Results/fixed2.json) and [3D](Results/fixed3.json) coefficients carry hashes for the inherited network, selected source, build and training history. [2D training traces](Results/train2.csv) and [3D traces](Results/train3.csv) list candidate gains and rollout losses.
- [Validation records in 2D](Results/valid2.csv) and [3D](Results/valid3.csv) precede the [public evaluation](Score.py). The [input hashes](Results/test-hashes.json) identify both public test objects.
