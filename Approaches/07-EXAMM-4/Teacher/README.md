# A recurrent teacher for EXAMM - 4

[Teacher.py](Teacher.py) trains a 59,139-parameter GRU on [synthetic 3D DEM contacts](../Data/README.md). The frozen [checkpoint](weights.pt) supplies [46,592 training predictions](predictions.csv) for student supervision. The largest benefit from retaining contact history was lower shear error. A memoryless analytical formula gave lower mean absolute normal force error.

## What the teacher sees

The [manifest](../Data/manifest.csv) assigns 68 complete simulations from 17 families to splits. The training set has 728 episodes, validation 358 and test 358. Every episode has 64 consecutive observations at 2 µs intervals. The four free-fall simulations have no contact rows. Each family occurs in every split, so the test measures transfer to new cases within known families. The expanded dataset includes mixed density and rolling resistance. The teacher predicts forces only and has no rolling torque output.

Each sequence starts with zero hidden state, including sequences sampled partway through an existing contact. This leaves earlier shear history unobserved. The teacher receives only x0–x10 at the current and preceding steps. These features describe grain radii, reduced mass, overlap, approach speed, slip magnitude, stiffnesses, damping ratios and friction. Folder, pair, timestep, prior target forces and hidden DEM state are excluded.

1. Standardize each feature using training statistics with a minimum scale of 0.015. Apply a 64-channel SiLU embedding and two unidirectional GRU layers of width 64.
2. Combine the embedding and final recurrent output in a hidden layer of width 64. Two softplus outputs give positive gains A and B. The scaled normal prediction is max(0, A x3 x6 + B x4 x8 √(x2 x6)). This supplies the spring and damping terms as prior structure while learning both gains.
3. A third output z gives signed shear along the slip direction, x10 × predicted normal force × tanh(z). Both outputs use 0.032 N per unit. The friction cap holds by construction. A scalar along slip cannot recover a full 3D shear vector.

Training used seed 5473, batches of 48 complete episodes, 28 epochs of AdamW and a cosine learning rate from 0.004 to 0.0002. Each component's error is divided by its training target RMS. Training minimizes mean squared error plus 0.2 times mean absolute error in these units. Validation mean squared error selected **epoch 24**. The training program loaded test contacts after freezing the teacher and exporting training predictions. This expanded study reuses cases from the pilot.

## Test results

[Per-split and per-family metrics](metrics.json) and [controlled comparisons](ablation.json) use 22,912 test rows. All errors below are in millinewtons.

| Predictor | Normal MAE | Shear MAE | Normal RMSE | Shear RMSE |
|---|---:|---:|---:|---:|
| Analytical spring and dashpot, velocity-only shear | 0.01239 | 0.17100 | 0.21234 | 0.36334 |
| Teacher reset every observation | 0.03463 | 0.17082 | 0.20944 | 0.33116 |
| Teacher retaining history | 0.02402 | 0.06932 | 0.20803 | 0.23227 |
| Small GRU trained on DEM | 0.04316 | 0.13498 | 0.22088 | 0.29794 |
| Small GRU trained on 70% DEM and 30% teacher | 0.04346 | 0.13532 | 0.22135 | 0.29855 |

The analytical control receives the same clipped inputs. It evaluates the unilateral normal spring and dashpot and limits the opposing shear dashpot to μFn, with no stored shear displacement. Two SpinningImpact episodes and one MixedDensity episode account for the 150 test rows at input limits. Teacher normal RMSE there was 2.553 mN against 0.02493 mN on the other rows. All rows remain in the reported scores.

[Ablation.py](Ablation.py) tests the blend with a fixed one-layer, eight-channel GRU using the same constrained readout. Three paired initializations of 691 parameters each use identical shuffled batches within each pair and 16 epochs per arm. The table averages each error over seeds. Soft targets increased shear MAE slightly in all three pairs, and normal MAE rose in two. The blend showed no average benefit here. The test isolates supervision in this fixed architecture. The [EXAMM search](../Evolution/Search.cpp) has its own evaluation.

## Reproduction

Use Python 3.12, PyTorch 2.15.0 CPU and NumPy 2.3.5. Run the commands from this folder. The first checks the packaged results. The second retrains into a separate directory. The third repeats the fixed-architecture comparisons with the packaged predictions.

```powershell
python -B Teacher.py --verify
python -B Teacher.py --output ../../../Checks/Teacher4/repeat68
python -B Ablation.py --teacher-fraction 0.30
```

Running `Teacher.py` without arguments refreshes the teacher files here. The CSV stores `folder,pair,step,fn,ft` in training manifest order and source row order. These are in-sample teacher outputs for distillation. Validation and test rows are excluded. Round-trip checks compare every identifier and float32 prediction. On the first 16 training sequences, streaming and episode evaluation matched exactly, and isolated evaluation differed by at most 2.99 × 10⁻⁸ scaled units.

An independent CPU retraining reproduced the weights, metrics and predictions byte for byte on this machine. [Metrics](metrics.json) includes SHA-256 hashes of each contacts file, the manifest, model source, weights and predictions. The prediction digest is `69d4a20e74925b4756ace12608e446b3e0d4e304f4a9a4bf6c03d1caaa889ce2`. A matching replay checks the exported force histories. Long-run stability requires a separate simulation test.
