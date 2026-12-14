# EXAMM‑13 motion proposal experiments

**Widening the deployed movement range explained most of the gain on recorded motion.** Fine-tuning the network on transport examples reduced the remaining approach error by another 34.8% with a matched output width. After release, some variants increased predicted intrusion. These measurements describe the first proposal from a shared network, before the full solver's routing and two exchanges.

[Matched refits](CoreScores.csv) · [Width controls](CoreHeads.csv) · [Transport by scene](CoreTransfer.csv) · [Training code](Core.py) · [Transfer fit](CoreTransfer.py)

## What changed

[EXAMM‑12](../../15-EXAMM-12/Train/README.md) evaluated each training centre against the next pose, then subtracted surface travel a second time in the intrusion term. On a rising horizontal plate that travels 0.65 mm per tick, an initially touching grain following the plate exactly received a 0.65 mm depth penalty. The new loss measures signed distance at the proposed endpoint against every moving box, the floor and stationary tray sides. It can select a different nearest face. This distance calculation is used in training and diagnostics only.

The old full-bed output function reduces a 0.650 mm proposal to 0.440 mm. The learned variant optimizes its positive width in log space with the recurrent graph and decoder. The free variant removes that transform. The first four experimental arms use the original 0.466627 mm width during evaluation. The raw training arms omit it while computing gradients. In the fixed arms it is part of the differentiable forward pass.

## Matched refits

Each fit starts with identical [EXAMM‑12 graph weights](../../15-EXAMM-12/Train/motion.json) and topology. These are gradient refits of a previously evolved graph. The flight coefficients remain fixed. All six arms use the same 144 AdamW updates of 384 windows within each of three seeds (1301, 1302, 1303). Selection compares checkpoints after 48, 96 and 144 updates on one common 4,096-window validation subset from the [original DEM corpus](../../13-EXAMM-10/Data/README.md). Every evaluation uses the corrected endpoint loss and the deployed output transform for that arm. Training relaxes the binary activity gate. Evaluation uses the hard gate.

Mean proposal vector error is in mm per 2.5 ms. The lift subset comprises 1,144 observations in overlapping windows from the flat lift family, with upwards-facing normals, more than 0.01 mm rising surface motion and a surface gap within 1 mm. A negative bias means vertical underprediction. Values average the selected checkpoints across seeds.

| Arm | Intrusion loss | Width in training | All steps | Lift steps | Lift vertical bias | Lift depth |
|---|---|---|---:|---:|---:|---:|
| Frozen12 | Original weights | — | 0.09733 | 0.22430 | −0.20370 | 0.12529 |
| OldRaw | Original | Omitted | 0.09729 | 0.22391 | −0.20339 | 0.12510 |
| EndpointRaw | Endpoint | Omitted | 0.09731 | 0.22419 | −0.20389 | 0.12551 |
| OldFixed | Original | Fixed | 0.09614 | 0.21583 | −0.18651 | 0.11775 |
| EndpointFixed | Endpoint | Fixed | 0.09614 | 0.21600 | −0.18716 | 0.11819 |
| EndpointLearned | Endpoint | Learned | 0.04995 | 0.06359 | +0.00206 | 0.01073 |
| EndpointFree | Endpoint | Removed | 0.04329 | 0.06404 | +0.00274 | 0.01093 |

Correcting the loss alone did little for proposal errors. The learned width reached 1.570 ± 0.002 mm across seeds (sample standard deviation). The free variant gave the lowest all-step error. Its stability requires autonomous trajectory checks.

## Transfer to sustained transport

EndpointTransport starts from the seed 1301 EndpointLearned checkpoint. It receives 144 additional updates with seed 1311. Each update uses 192 original and 192 new training windows. For each of the 256 transport training scenes, sample 48 grains in each of four 32-step windows covering onset, approach, release and a later hold. The fitted width reached 2.229 mm. The additional fit changes both data and training budget.

[CoreTransfer.py](CoreTransfer.py) then replays all 144 grains in each of 64 validation scenes from the new dataset. Each starts with zero recurrent state 32 steps before the scheduled stop and carries state across to 32 steps after it. Positions, prior displacements and neighbours come from the recorded reference at each tick. The two phases each span 80 ms. Each row averages scenes equally across 16 groups, whose radius and duration variants share seeds.

| Weights | Output width in mm | Approach error | After error | Approach intrusion | After intrusion |
|---|---:|---:|---:|---:|---:|
| Frozen12 | 0.467 | 0.09459 | 0.08624 | 0.03205 | 0.00181 |
| Frozen12 | 1.567 | 0.03349 | 0.03421 | 0.00488 | 0.00207 |
| EndpointLearned | 1.567 | 0.03173 | 0.03324 | 0.00436 | 0.00256 |
| Frozen12 | 2.229 | 0.02734 | 0.02598 | 0.00478 | 0.00217 |
| EndpointTransport | 2.229 | **0.01781** | 0.02313 | **0.00276** | 0.00208 |
| EndpointFree | None | 0.02216 | **0.01924** | 0.00476 | 0.00252 |

The matched-width comparison isolates the change to the weights. EndpointTransport gave additional reductions of 34.8% before the stop and 11.0% after it relative to Frozen12 at the same width. Relative to the original Frozen12 deployment, mean intrusion after the stop increased from 0.00181 to 0.00208 mm. Validation windows are correlated. The cumulative column sums one-step residuals within each phase. It does not propagate predicted positions into the next neighbourhood. No test case, full-bed runtime or TRACE measurement enters these tables.

## Reproduce

Run in this folder with Python, NumPy and CPU PyTorch. Generate the [EXAMM‑10 windows](../../13-EXAMM-10/Evolution/README.md) including the extractor DLL and the EXAMM‑13 transport corpus first. Adjust the two scratch roots if needed. Each output folder contains the graph, HLSL network and matching proposal head. Keep them paired. The summary regenerates the three CSVs here.

~~~powershell
$old = '../../../../Checks/Examm10'
$run = '../../../../Checks/Examm13'
python -B CoreCheck.py
python -B Core.py $old "$run/Core"
python -B Core.py $old "$run/Core/seed1302" --seed 1302
python -B Core.py $old "$run/Core/seed1303" --seed 1303
python -B CoreTransfer.py $old "$run/Data" "$run/Core"
python -B CoreSummary.py $old "$run/Data" "$run/Core"
~~~

[CoreCheck.py](CoreCheck.py) validates ten distances and gradients including translation, rotation, face switches, slot edges and tray walls. Both output-head checks passed. Reconstructed clearance agreed with the original encoded clearance to within 0.000003 mm on the legacy validation sample. Each candidate reloads its exported graph and checks that its validation score matches to within 0.000001.
