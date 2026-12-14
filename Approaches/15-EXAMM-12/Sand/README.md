# EXAMM - 12 on Sand

[Network and training method](Method.md) · [Frozen 2D model](Results/locked2.json) · [Frozen 3D model](Results/locked3.json) · [Paired results](Results/paired.csv) · [Validation controls](Results/controls.csv)

This is an **offline CPU transfer experiment**. It predicts the trajectories of material points in the public [GNS Sand datasets](https://github.com/google-deepmind/deepmind-research/tree/master/learning_to_simulate) from two initial frames. The real-time litter scene has its own model. Sand results cannot establish full-bed speed or the accuracy of litter contacts.

Each point carries a symmetric tensor, a local velocity moment, a dilation channel and a recurrent tanh unit. The tensor Relay exchanges motion through shared lattice nodes. Evolution searches 27 real parameters and two optional links per dimension. Quadratic interpolation, directional features, compression gates and the material-informed initialization give the model strong priors. The prediction proceeds without an analytical solver or a boundary projection applied afterward.

![Position and velocity RMSE over the 300 predictions](Results/Rollout.svg)

## Test results

**Mean position error cleared the 30% reduction target** in both dimensions on these simulated Sand cases. The 2D comparison uses direct checkpoint replay. The full 3D comparison uses published single-run values.

| Comparison | Scenes | Reference mean | EXAMM - 12 | Error reduction | Paired 95% interval | At least 30% lower |
|---|---:|---:|---:|---:|---:|---:|
| 2D TRACE checkpoint | 30 | 93.03 mm | 47.72 mm | 48.70% | 42.03–54.73% | 23 |
| 2D TRACE appendix | 30 | 93.26 mm | 47.72 mm | 48.83% | 42.25–54.64% | 24 |
| 3D TRACE appendix | 100 | 98.91 mm | 25.36 mm | 74.36% | 72.14–76.31% | 98 |
| 2D EXAMM - 11 | 30 | 147.70 mm | 47.72 mm | 67.69% | 64.31–70.73% | 30 |
| 3D EXAMM - 11 | 100 | 113.73 mm | 25.36 mm | 77.70% | 76.08–79.26% | 100 |

Every paired scene had lower mean position error. The 3D checkpoint archive covers **only scene 71**, the smallest by particle count. Here the new model measured 27.94 mm versus TRACE’s 115.01 mm. No full-set 3D checkpoint claim follows from this example.

| Metric | Sand 2D | Sand-3D |
|---|---:|---:|
| Final mean position RMSE | 64.27 mm | 35.44 mm |
| Mean velocity RMSE | 0.2994 m/s | 0.1453 m/s |
| Last-step velocity RMSE | 0.0864 m/s | 0.0310 m/s |
| Median predicted to reference peak kinetic energy ratio | 0.99997 | 1.00097 |
| Mean normalized kinetic energy curve error | 0.0111 | 0.0073 |

The [step ranges](Results/phases.csv) show where the improvements occurred. Over predictions 21–80, the new 2D model averaged 21.02 mm position error, the author checkpoint 44.92 mm and EXAMM - 11 90.67 mm. Over steps 241–300 their velocity errors averaged 0.177, 0.271 and 0.617 m/s respectively. The 2D short-window RMSE dropped from 8.14 mm in EXAMM - 11 to 2.17 mm. These differences describe trajectories. They do not identify individual collision errors.

## What learning contributed

The [controls](Results/controls.csv) compare the selected models with other parameter settings on validation data. These results average the 300 predictions, excluding the zero-error seed. Every model starts from the same two observations. The prior already contains calibration information. Each ablation removes paths from the frozen weights without retraining.

| Mean validation position RMSE | 10 scenes in 2D | 3 scenes in 3D |
|---|---:|---:|
| Calibrated prior before new search | 108.64 mm | 85.13 mm |
| **Trained model** | **56.13 mm** | **23.68 mm** |
| Disable only the tanh self-loop | 68.32 mm | 28.78 mm |
| Disconnect all four tanh outputs | 82.58 mm | 61.55 mm |
| Reset tensor, slack and tanh history | 212.89 mm | 206.74 mm |
| Also remove first-moment feedback | 232.27 mm | 192.96 mm |

The scalar neuron helps even with the evolved tensor coefficients retained. Removing all four outputs raises mean error by 26.44 mm in 2D and 37.87 mm in 3D. The control with all hidden feedback removed does slightly better in 3D than retaining the moment alone. The tiny validation set and the lack of separately retrained controls limit causal interpretation.

## Reproduction and limitations

A [second driver](Audit.py) repeated all 130 long simulations without prediction caches. It used the same compiled network and independently calculated the position and velocity statistics in float64. The largest absolute discrepancy from the archived float32 results was below 8.22 × 10⁻⁹ m for position and 5.31 × 10⁻⁸ m/s for velocity. The [audit](Results/audit.csv) checks computational reproducibility on this machine. It does not establish accuracy on new material types.

**Point centres sometimes crossed the nominal box.** The model leaves them uncorrected. Across the recorded states, 30 of 38,104 IDs in 2D and 138 of 996,690 in 3D crossed a face. Their maximum excursions were 0.885 and 1.861 mm. The simulated references also crossed a face for 63 and 399 IDs, reaching 4.91 and 10.50 mm. A smaller excursion count is not by itself an accuracy measure. In a separate [isolated fall check](Results/probe.csv), neither dimension showed measurable lateral drift at the box centre. Effective downward accelerations over 40 steps were 9.72 and 9.68 m/s².

[Provenance checks](Results/provenance.csv) found no exact repeated payload or two-frame seed among 70 local training-file records and 130 official test records. The seven hashes in the [historical sensitivity study](../../09-EXAMM-6/Results/material.csv) match this experiment’s training scenes. A separate [earlier wall estimate](../../09-EXAMM-6/Data/Calibration/Material.md) cited training-file record 5 in 2D, now part of validation. Earlier public scores influenced the design. Treat these results as exploratory. All test scores and supplemental checks used frozen parameters.

## What the comparison measures

The [2D](Results/trajectories2.csv) and [3D](Results/trajectories3.csv) tables preserve the original scene order and particle IDs. For each scene, the score takes the root mean square of the vector distances between matched points at each frame, then averages frames. The reported rollout mean includes the unchanged second seed and 300 predictions at 2.5 ms. `roll_future` excludes that anchor. Velocity errors compare backward differences over the 300 predictions. The 2D short test resets state from each new pair of frames for fifteen consecutive 20-step windows. Each scene has equal weight.

The direct comparison reuses the [archived author checkpoint runs](../../14-EXAMM-11/Authors/Results/checkpoint.csv). The [published comparison](../../14-EXAMM-11/Authors/Results/appendix.csv) uses the rounded rows of [TRACE v2, Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2#A1). Those rows differ slightly from direct replay. [Compare.py](Compare.py) pairs scene IDs and counts and computes percentile intervals over 10,000 resamples of matched scenes. These intervals exclude differences between training seeds.

The [EXAMM - 6 analytical material-point experiment](../../09-EXAMM-6/Results/README.md) reported 36.8 mm and 23.8 mm on these same long tests. It is a separate hybrid baseline. This study targets improved recurrent prediction relative to EXAMM - 11 and TRACE. The network is specific to the fixed Sand benchmark. It has no moving scoop, no friction variation at inference and no measured contact forces. Neither GPU throughput nor physical accuracy on a real material was tested here.
