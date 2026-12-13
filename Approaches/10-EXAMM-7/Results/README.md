# EXAMM - 7 results

[Open the Sand comparison](Sand/Report.html) · [Inspect the GPU trials](GPU/Report.html) · [Source and controls](../README.md)

The discrete grain model missed the 30% rollout error target in both dimensions. Learning contact weights improved mean trajectory error over uniform weights. The model still dissipates energy poorly in Sand-3D and allows deep compression during scooping. Performance of the packaged solver and prediction accuracy on Sand are separate measurements.

## Published Sand protocols

The [paper](https://arxiv.org/html/2609.02991v2#A1) gives rounded TRACE aggregates in Tables A.3 and A.4. The [test harness](../Paper/README.md) checks the original public objects. All variants use the same first two states. There are 30 2D and 100 3D scenes with 300 steps each. The short test resets to observed states every 20 steps. Smaller position RMSE is better.

| Mean position RMSE | Uniform | Learned graph | Adapted | Published TRACE | 30% below TRACE |
|---|---:|---:|---:|---:|---:|
| 2D long | 0.19564 | 0.17236 | 0.17626 | 0.09330 | 0.06531 |
| 2D short | 0.00765 | 0.00730 | 0.00950 | 0.00420 | — |
| 3D long | 0.19569 | 0.18766 | 0.16974 | 0.09890 | 0.06923 |

[Graph](Sand/Graph.json) reduced long trajectory error by 11.90% in 2D and 4.10% in 3D versus [uniform weights](Sand/Uniform.json). Its mean 2D deposit error increased from 0.23832 to 0.49230. Its median ratio of predicted to reference peak kinetic energy in 3D was 2.014, compared with 0.992 for TRACE. [Adaptation](Sand/Adapted.json) brought this ratio to 1.019 and improved 3D trajectories. It made the 2D trajectory error worse. This exploratory follow-up used a small training prefix to tune interaction distance, gains and constrained velocity feedback. It also changed the number of position corrections.

These CPU experiments transfer the contact models into discrete spheres without spin, using scaled radii and a different projection procedure. The dataset comes from a material point method. The comparison cannot establish GPU speed relative to the paper. The separate [EXAMM - 6 study](../../09-EXAMM-6/Results/README.md) includes a continuum solver with different physics. It is inappropriate to attribute every difference across the two studies to network quality.

## Contact learning

- Across 33 held-out simulations with 2,258 labelled intervals, [mean impulse error](../Evolution/README.md) fell from 1,246.69 to 1,177.25 nN·s against the analytical control. The 41.30% reduction applies only to the 136 impact intervals. Resetting recurrent state gave a slightly smaller 1,175.61 nN·s. The selected cell mostly tracks age and these tests show no benefit from history.
- The [aggregation fit](../Data/README.md) reduced error in recorded net grain impulses by 0.33%. The [material fit](../Data/Material.md) recovered the nominal sphere mass law and inverse inertia from the synthetic DEM generator. Sliding friction RMSE improved, but its absolute error grew from 0.0383 to 0.0572.
- The [surface model](../External/README.md) produced a normal impulse per mass MAE of 0.03303 m/s and a tangential MAE of 0.00927 m/s on 2,142 held-out moving plate candidates. The [free-flight fit](../External/flight.json) used 3,874 training intervals and 2,780 test intervals. Its training data excluded contacts.

## Packaged Windows trials

[Graphics device](GPU/device.txt) · [Per-frame records](GPU/frames.csv) · [Nine trials](GPU/summary.csv) · [Trial design](../Check/README.md) · [Build hashes](payload.csv)

The RTX 5070 Ti ran a fresh 1,850,398-grain bed for each of three paths with each solver. The table shows GPU milliseconds per simulated frame and the number of pairs compressed by more than half their summed radii at frame 74. The 05 scene is the archived compact TRACE implementation.

| Stroke | TRACE ms | EXAMM - 6 ms | EXAMM - 7 ms | TRACE severe | EXAMM - 6 severe | EXAMM - 7 severe |
|---|---:|---:|---:|---:|---:|---:|
| Straight | 25.55 | 21.53 | 31.45 | 0 | 251 | 23,533 |
| Tilt | 40.35 | 24.13 | 57.40 | 52 | 1,992 | 32,105 |
| Arc | 28.83 | 25.11 | 54.19 | 61 | 1,647 | 9,743 |

Across the three strokes mean times were 31.57 ms for compact TRACE, 23.59 ms for EXAMM - 6 and 47.68 ms for EXAMM - 7. The new solver used 51.0% more GPU time than compact TRACE. It recorded no history allocation failures. Severe compression still exceeded both baselines on every stroke. With one trial per configuration and stroke, timing variability remains unquantified.

An early direct solver had a mean grain height of 20.03 mm and 3,577,264 lost records in the observation at frame 100 of the straight stroke. After expanding storage and limiting simultaneous impulses, a preliminary run still showed 84,217 severe pairs at frame 74. The revised bound permits a limited release of compression above 5.5% of the summed radii. A preliminary straight trial with this change counted 23,821 severe pairs. These are development observations. The final trials above include the subsequent free-flight and material fits.

The [Windows simulator](player.csv) loaded all ten scenes and reloaded all eight recurrent scenes. Its [EXAMM - 7 stroke](lift.png) raised 4,840 grains above 75 mm. Mean height was 25.32 mm at the start and 24.59 mm after tipping. Reset and reload both restored the initial values. All 181 controller observations arrived and contact storage overflow stayed at zero.

## Small controlled checks

- [D3D11 software tests](kernel.txt) passed all 56 column loads. None of 144 equal-mass impacts increased energy. The largest final-to-initial energy ratio was 0.659. This result applies to isolated pairs only.
- [Deployed shader probes](GPU/probes.txt) checked acceleration, four stationary rail holds and downhill release. They test a single grain. They cannot rule out upward drift caused by a large pack.
- [Inference comparison](../Parity/README.md) checked 20 channels across 2,048 steps. The largest wall response discrepancy between CPU and shader was 0.0000012 m/s.

## Next experiment

Train on sustained compression and release with moving neighbours. Compare an evolved directional tangential state against a matched memory-free network. Evaluate trajectory error, penetration, slip, tool work, energy decay and measured GPU time in the same selection loop. For Sand, compare against the existing continuum transfer at an equal integration budget and choose hyperparameters on validation scenes before the next test run.
