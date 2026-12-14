# Training EXAMM - 12 for the litter bed

[Scene](../README.md) · [Motion graph](motion.json) · [Pulse weights](pulse.json) · [Edge weights](edge.json) · [Column model](../Air/README.md) · [Independent Sand study](../Sand/README.md)

## Motion and recurrence

[Core.py](Core.py) starts from the [trained DEM winner](../../13-EXAMM-10/Train/DEM/motion.json). All 20 input biases, the hidden and output biases, all enabled graph weights including both recurrent connections, and all three decoder layers receive gradients. The two fitted isolated-flight coefficients are fixed in this branch. The separately fitted column head handles unsupported groups. [Features.h](../../13-EXAMM-10/Features.h) specifies the observations and eight vector directions. Every grain shares the same weights. History is local to the grain or the directed contact.

The data source is the [1,000-scene DEM corpus](../../13-EXAMM-10/Data/README.md) with [numbered inputs](../../13-EXAMM-10/Data/Inputs) and [predefined splits](../../13-EXAMM-10/Data/manifest.csv). No full-box evaluation trajectory supplies a gradient. The training loader samples the 179,200 overlapping windows from the 800 training scenes with replacement. Each window carries 32 consecutive displacement targets in mm at 400 Hz. A random walk perturbs the prior displacement and the network propagates its hidden state through the entire window. The loss includes pointwise error, cumulative displacement, squared motion mismatch, spurious movement in quiet intervals, predicted surface intrusion and an activity label. The normalized squared-speed term approximates energy mismatch per mass. It does not impose energy conservation.

Two generations each compare three descendants from a common parent. The first preserves existing connections. Each other candidate adds a state channel and four recurrent edges. All candidates in one generation share the random training sequence and each gets 216 AdamW updates of 1,024 windows. The lowest validation objective at any epoch survives. These mutations are a small local search around a graph evolved by EXAMM. They do not rerun the entire upstream population engine.

[Selection history](core.csv) shows that the existing two-state topology won both generations after retraining. The validation objective on 6,144 windows fell from 0.068486 to 0.067666. Mean step error fell from 0.04407 to 0.04372 mm. Clearing recurrent state every step raised the final objective to 0.069338. Quiet motion and the energy term both worsened slightly. These are predictions from recorded observations. A sequence of cumulative residuals does not substitute for a free-running test.

## Learning an indirect response

[Contacts.py](Contacts.py) reconstructs the stationary trajectory from the driven DEM trace and the stored per-step differences. The two branches share initial state and differ in the boundary command. [Training](contacts-train.csv), [validation](contacts-valid.csv) and [test](contacts-test.csv) use 240, 30 and 30 distinct pulse scenes. Each scene supplies 224 recorded windows. The short histories are correlated within a scene.

Each slow grain selects the neighbour with greatest lateral travel weighted by the same gap kernel used for the graph. Ties prefer the smallest ID. [Pulse.py](Pulse.py) processes gap, orientation, relative travel, vertical motion, speed, local mean travel, sender strength, local packing, sender vertical motion and sender alignment with the mean. The four possible vector contributions come from the grain, neighbourhood mean, sender and normal component of relative motion. Their coefficients and activity score are learned. Training supervises both absolute responses and their difference. Directly touched driven examples are excluded from the indirect loss. Stationary observations, including near-zero targets, constrain false motion.

We trained one two-channel and two four-channel tanh recurrent candidates for 600 updates each. The [selected fit](pulse.csv) used seed 1222 at epoch 8. Training used positive sender strength. Deployment also checks surface travel and uses the cutoffs in [Policy.hlsl](Policy.hlsl) to manage work. The unfiltered head is too permissive on quiet examples. [Raw-head results](pulse-audit.json) and [scheduled replay](../Results/replay.json) therefore answer different questions.

For runtime, each receiver has room for one incoming contact. A 16-byte record holds a peer ID, an update stamp and four half-precision hidden values. This costs 29,606,368 bytes at full count, plus the separate pre-existing grain state. Only an exact match on both key and preceding update retrieves state. A change of sender, a missed observation or a reset clears its effect. Other neighbours contribute via pooled features.

### Replay on recorded pulse inputs

The [software shader test](../Test/Replay.hlsl) calls the actual packing and inference functions using a D3D11 WARP device. The comparison covers 215,040 grain steps per split, with no acceptance disagreement against the float32 PyTorch model. The largest vector discrepancy was below 0.000008 mm. The test supplies the recorded local graph and omits the full-bed spatial schedule, release routing and the later exchanges.

| Slow, indirect examples | Validation | Test |
|---|---:|---:|
| Response above 12 µm in the paired reference | 22,066 | 22,694 |
| Head evaluated | 14,477 | 14,510 |
| Accepted after output threshold | 12,572 | 12,382 |
| Prediction aligned with driven lateral motion | 12,021 | 11,765 |
| Mean error predicting zero motion | 13.14 µm | 12.91 µm |
| Mean error including skipped examples | 7.56 µm | 7.83 µm |
| False emissions on the separate quiet subset | 34 / 1,288 | 37 / 1,138 |

The indirect subset starts below 0.024742 mm of total travel, has no encoded surface motion, has an indirect-only force path and exceeds 0.012 mm horizontal driven-minus-held displacement. The error target is actual driven displacement. For the quiet subset, actual horizontal travel is below 0.001 mm. Its mean error rose from 0.51 to 0.84 µm on the test split. The two rows describing alignment and acceptance are counts, with the first a subset of the second.

## Exchange and cost

[Edge.py](Edge.py) retains the learned three-unit radial branches for pairs and walls, fits three additional pair units and retrains the pooling attenuation. Two passes share weights. Each training example begins from a perturbed, compressed 144-grain DEM patch. Subsequent steps use reference increments with a fraction of the prior predicted error. Gradients pass through predicted positions and both exchange layers. The neighbour graph is rebuilt each layer. The four-step objective combines distance from the reference, compression depth with an extra cost for deep pairs, energy mismatch and step residuals. Six steps are used for validation. [The second fit](../Results/edge-deep.csv) increases compression and limits attenuation. It performed worse on the full sweep.

[Seven full-bed pilots](../Results/pilots.csv) tested routing and message changes. The lowest observed mean and p95 came from pilot 7, which still had 88 severe pairs at the end of the sweep. Pilot 5 lowered the pressure threshold to 0.105 and reduced that count to 69 but took 19.23 ms. The final run uses 0.014 mm minimum weighted sender travel and 0.006 mm minimum predicted travel. Sender and output thresholds, sparse updates, scene geometry and the search budget are engineering choices. GPU time affected candidate selection after training. No per-generation GPU timing or bandwidth measurement was used for the motion graph. The pilots changed multiple settings and the same path appears in the main timing run. A fresh blind path and more random seeds are needed.

## Reproduce

Use Python 3.12 with CPU PyTorch and NumPy. Build the [version 10 DEM windows](../../13-EXAMM-10/Evolution/README.md) first. Run these commands in this scene folder, with scratch paths pointing outside the versioned project. The training programs regenerate the archived coefficients and shader includes. Keep scratch binaries outside Git.

~~~powershell
$old = '../../../Checks/Examm10'
$work = '../../../Checks/Examm12/Train'
New-Item -ItemType Directory -Force -Path $work
python -B Train/Core.py $old $work
python -B Train/Contacts.py $old $work
python -B Train/Pulse.py $work
python -B Train/Edge.py $old
python -B Train/Edge.py $old --stress
clang++.exe -std=c++17 -O2 -static Test/Replay.cpp -ld3d11 -ld3dcompiler_47 -o "$work/Replay.exe"
python -B Test/Check.py $work
../../Tools/Build-EXAMM12.ps1 -Compiler clang++.exe
./Test/Counts.ps1 -Scratch $work
~~~

See [Air](../Air/README.md) for the actual release training commands. The [benchmark procedure](../Bench/README.md) measures the frozen package. [Pilots.py](Pilots.py) aggregates original development directories Pilot1 through Pilot7 if retained. Earlier binaries from those exploratory settings are excluded. The current build needs only the committed weights and shader sources.
