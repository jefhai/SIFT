# EXAMM - 9 · Frozen CPU transfer to Sand

[Full-split scores](Results/Frozen.json) · [Paired comparisons](Results/Paired.json) · [Weights and software hashes](Results/Provenance.json) · [Simulator](Frozen.cpp)

EXAMM - 9 kept every predicted particle centre inside the box over all 300 steps. It still missed the target of 30% lower mean rollout error than TRACE in both dimensions. The largest discrepancy occurred early in the trajectory, when the model produced too much kinetic energy. In the 3D test the average normalized energy curve peaked at 11.58 at step 9. The median of individual peak ratios was 7.92.

| Measurement | EXAMM - 9 | EXAMM - 8 Constraints | Published TRACE | 30% reduction goal |
|---|---:|---:|---:|---:|
| 2D mean rollout RMSE | 0.281822 | 0.289375 | 0.0933 | 0.06531 |
| 2D mean final RMSE | 0.225574 | 0.242678 | 0.1175 | |
| 2D mean 20-step RMSE | 0.061378 | 0.043726 | 0.0042 | |
| 2D mean deposit error | 0.178662 | 0.510671 | 0.0785 | |
| 3D mean rollout RMSE | 0.192427 | 0.206123 | 0.0989 | 0.06923 |
| 3D mean final RMSE | 0.168167 | 0.183736 | 0.1113 | |
| 3D median peak energy ratio | 7.921502 | 4.078976 | 0.992 | |

Lower errors are better. The ideal peak energy ratio is one. The EXAMM - 9 run used the joint motion checkpoint, containment-trained edge weights, activity threshold 2.242465734 and three message rounds.

![Mean position RMSE and normalized kinetic energy over 300 predictions](Results/Transfer.png)

The error chart compares recorded EXAMM trajectories. Energy curves compare predictions with the Sand reference and normalize each trajectory by its own reference peak. The published TRACE results are rounded aggregates from [TRACE v2, Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2). We used those tables for comparison. We did not run TRACE, infer its per-step curves or compare its GPU timing to local CPU process times.

## What the comparison can answer

Models can train on different simulators and still face the same evaluation. The result then compares complete trained systems, including the effects of training data. [TRACE, sections 3.1–3.3 and Appendix A.1](https://arxiv.org/html/2609.02991v2) evaluates randomized material point method (MPM) sand trajectories. This study uses the same public test splits for **transfer** from discrete element method (DEM) litter and synthetic panel data. One 8.33 ms learned interval per 2.5 ms reference interval creates a substantial mismatch. Neither a model ranking at equal physical time nor a causal advantage for a network architecture follows from this test.

For an equal-time comparison, freeze a 2.5 ms model or train with the timestep as input. Match the seed frames, unit conventions, horizon, reset policy, averaging and energy definition. Keep the test cases out of selection. For an architecture comparison, train both methods on identical training subsets and tune only on validation trajectories under reported resource budgets. Include a DEM-only arm, an MPM-only arm and a mixed arm to estimate the training-data effect. No new MPM implementation is required to use the existing training trajectories. Rerun both models on common hardware before making any speed claim. Because the public tests have been inspected during development, reserve a fresh blind suite for confirmation.

## What changed relative to EXAMM - 8

The [earlier frozen export](../../11-EXAMM-8/Paper/README.md) serves as the paired control. Results improved most for 2D deposit shape, while every short 2D trajectory had higher error and every 3D peak energy ratio moved farther from one.

| Metric | Change in mean error | 95% paired interval | Lower error |
|---|---:|---:|---:|
| 2D rollout RMSE | 2.61% lower | 0.81–4.46% lower | 19 of 30 |
| 2D final RMSE | 7.05% lower | 4.50–9.68% lower | 25 of 30 |
| 2D deposit error | 65.01% lower | 54.53–73.46% lower | 28 of 30 |
| 2D short RMSE | 40.37% higher | 35.37–45.42% higher | 0 of 30 |
| 3D rollout RMSE | 6.64% lower | 6.02–7.30% lower | 100 of 100 |
| 3D final RMSE | 8.47% lower | 7.65–9.33% lower | 99 of 100 |

[Compare.py](Compare.py) checks the original file hashes, scene order, particle counts and reference diagnostics. It resamples whole matched trajectories 10,000 times with seed 9367. Percentile intervals summarize variation across scenes for the two fixed models. The training data, motion weights, contact graph, and early activation threshold changed together. This comparison cannot attribute the difference to one component.

## Boundary and motion diagnostics

| Track count | 2D EXAMM - 9 | 2D EXAMM - 8 | 2D reference | 3D EXAMM - 9 | 3D EXAMM - 8 | 3D reference |
|---|---:|---:|---:|---:|---:|---:|
| All tracks | 38,104 | 38,104 | 38,104 | 996,690 | 996,690 | 996,690 |
| Ever outside | 0 | 7,100 | 63 | 0 | 108,724 | 399 |
| Outside at the end | 0 | 2 | 30 | 0 | 9 | 298 |
| Static on final step | 8,665 | 37,616 | 74 | 555,839 | 966,617 | 30,588 |

Each track counts once if its centre passes any box face during 300 predictions. The test uses the metadata dimensions with no radius inset. A final-frame test alone misses earlier excursions. Static IDs have identical float32 coordinates at steps 299 and 300. This metric gives no direct information about which gate stopped a particle.

The per-scene measurements and step curves are in [2D long](Results/Frozen-2/trajectories.csv), [2D short](Results/Frozen-2-short/trajectories.csv) and [3D long](Results/Frozen-3/trajectories.csv).

## Model and protocol

This is a zero-shot transfer of a discrete litter model to material-point trajectories. The model received no Sand training examples or test labels. Each long prediction reads just two seed frames, initializes recurrent memory to zero, then generates 300 predictions. The 2D short protocol starts a fresh process for each of 15 windows of 20 predictions. The [common harness](../../09-EXAMM-6/Paper/README.md) scores all 30 two-dimensional and 100 three-dimensional test scenes with equal scene weights. Long rollout means include the initial shared position and 300 future errors. Short means use the 20 predictions after each reset. Whether the published short mean includes the corresponding seeds is uncertain.

Sand has no per-particle radius labels. Assumed radii of 0.0036 in 2D and 0.0068 in 3D map to a 1 mm reference radius. The side lengths are 0.8 and 0.6 dataset units before scaling. In 2D we omit z faces and z displacement. As in [EXAMM - 8](../../11-EXAMM-8/Paper/README.md), one learned 120 Hz update predicts one 400 Hz dataset step. The 300 updates therefore represent 2.5 seconds at the model cadence and 0.75 seconds in the data. This timing mismatch limits the interpretation of both energy and trajectory errors.

[Frozen.cpp](Frozen.cpp) compiles the actual gate, motion and edge shader functions as C++. A wrapped spatial hash reconstructs neighbourhoods from the current predicted positions. The motion encoder observes the closest planar face. The initial travel comes from consecutive seed positions. Later travel includes the complete previous graph update.

1. The early gate uses the prior displacement and the nearby maximum. Static Sand walls contribute no travel. A score at or below 2.242465734 clears memory and displacement.
2. Active particles invoke the recurrent motion network. A zero proposal keeps newly computed memory and receives no graph update. All particles remain visible to neighbours.
3. Three tied graph layers reconstruct positions from the start state and accumulated displacement. All particles read a common snapshot per layer. First the pair network aggregates radial messages with learned density attenuation. Then the surface network evaluates each planar face at the pair-adjusted position. At corners, contributions from separate faces are summed. Only the final displacement is published.

The simulator adds no analytical acceleration, collision impulse, damping or positional projection. It preserves the relative order of these operations in [Contacts.hlsl](../Contacts.hlsl). Floating-point neighbour accumulation can differ from parallel execution.

## Independent checks

[Run.py](Run.py) verifies that the shader sources match the exported JSON weights, checks the activity gate and driver layer count, and hashes inputs before and after evaluation. [Probe.py](Probe.py) reimplements the same observations and graph using all-pairs NumPy operations without the spatial hash. Both predictors ran five steps on 13 synthetic points in each dimension. The maximum axis disagreement was 2.54e−6 mm or less. [Six additional lattice probes](Results/GateChecks.json) covered 271 classifier-suppressed outputs after early activation. The [lattice replay](GateProbe.py) matched the compiled trajectories within 1.68e−6 mm. Repeating the process with identical inputs gave bit-identical trajectories. The executable rejected streams with a third frame.

## Reproduction

Use LLVM-MinGW clang++, Python with NumPy and Pillow, and the original [test files](../../09-EXAMM-6/Paper/README.md). From the Sift root, choose a fresh output directory. Add `--probe-only` to the first command for just the synthetic checks.

```powershell
$src = 'Approaches/12-EXAMM-9/Paper'
$out = 'Checks/Examm9/Paper/Final'
python -B "$src/Run.py" --compiler clang++.exe --data Checks/Examm6/paper-input --out $out --workers 5
python -B "$src/GateProbe.py" $out
python -B "$src/Compare.py" $out
python -B "$src/Plot.py" $out
```
