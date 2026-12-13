# EXAMM - 4

Launch [Sift](../../Play/Sift.exe) and choose **7 · EXAMM - 4**. Return to the menu with **Esc**. The [compiled scene](../../Assets/StreamingAssets/Approaches/07-EXAMM-4) is independent of the six earlier releases. EXAMM - 2 remains the default.

## How the scene works

[EXAMM4.dll](EXAMM4.cpp) owns the D3D11 physics world. Unity supplies the scoop pose, draws the grains and presents the controls. The DLL advances the same 1,850,398 dry spheres as the other full-bed scenes. Sleeping grains keep their identity and position. The initial bed weighs 8.357807 kg under the assumed material density.

[The solver](Contacts.hlsl) applies gravity at 9.80665 m/s². It calculates sphere mass from radius and 1,600 kg/m³, sphere inertia, the contact normal, the relative surface velocity including spin, and collisions with the [scoop](../Scoop.hlsl) and tray analytically. Airborne grains receive no learned force. The moving tool is kinematic. The material model uses nominal normal and tangential stiffnesses of 220 and 121 N/m and friction 0.56.

**One network is shared across all grain contacts.** It never allocates a model per grain. Each directed contact is matched by neighbour ID and carries one learned float, the prior normal and a three-component tangential spring. The GPU reserves two float lanes for the learned history in a 32-byte contact record. The released model uses one. A second bank prevents read/write races. Grain spin also has two banks. When a pair separates, the old state expires. A near-reversal of the contact normal clears ambiguous history. The model infers a small stiffness correction and a signed fraction of the available friction. The solver transports stored shear as the grains rotate, bounds damping and shear, and applies an analytical rolling impulse. Forecasting and extra local scoop passes use a separate inherited controller.

## From simulation to model

1. [68 numbered case folders](Data/manifest.csv) store 17 families with four seeds each. For example, [001-DenseLoad-train-1](Data/001-DenseLoad-train-1) has its initial grain state, contacts, episode index, trajectory summary and final state. [Data notes](Data/README.md) cover loads, unloading, one-second rest, spin, moving slats, changing neighbours, mixed densities, explicit rolling resistance and free flight.
2. [The teacher](Teacher/README.md) trained on 46,592 contact rows. Its validation checkpoint generated only training targets. Another 22,912 rows were reserved for validation and 22,912 for evaluation. Free flight is checked independently. The reference is synthetic, double-precision DEM at 2 µs per tick.
3. [Two EXAMM searches](Evolution/README.md) selected progressively smaller networks using force and trajectory errors, energy loss, overlap, separation, resting contact, actual GPU inference time, an estimate of bandwidth cost and recurrent state size. We keep the genomes, settings, data mappings, scores and [shader](Evolution/Winners/02-Small/Genome.hlsl) with the approach.

## What the measurements show

| Predictor | Parameters | Learned state per directed contact | Normal MAE, mN | Shear MAE, mN | GPU µs per 131,072 slots |
|---|---:|---:|---:|---:|---:|
| Analytical velocity-only control | — | 0 | 0.01239 | 0.17100 | — |
| Two-layer GRU teacher | 59,139 | — | 0.02402 | 0.06932 | — |
| Medium EXAMM | 73 | 8 bytes | 0.02045 | 0.19108 | 4.759 |
| **Small EXAMM, deployed** | **37** | **4 bytes** | **0.01571** | **0.19860** | **3.887** |

[Held-out force and impact results](Evolution/Results/heldout.csv) cover the model in isolation. Both evolved winners settled 56 of 56 axial loads and had zero excess-energy cases or failures across 128 impacts. The small network reduced median contact-kernel time by 18% relative to medium. Shear error increased. The analytical control still wins on normal-force MAE, and the teacher wins on shear. The [paired ablation](Teacher/README.md) found no average benefit from soft targets in a fixed small GRU. These tests do not establish an accuracy advantage for distillation.

### Full bed on a GeForce RTX 5070 Ti

Each entry averages two runs of 220 frames with eight 1/480 s advances per frame. GPU timestamps cover the solver and its output copy. They exclude rendering. The comparison uses identical initial particles and tool motion. [Protocol](Check/README.md) · [First run](Check/final/summary.csv) · [Repeat](Check/confirm/summary.csv) · [Single-grain probes](Check/Probes.txt).

| Motion | EXAMM - 2, ms/frame | EXAMM - 4, ms/frame | EXAMM - 4 history reuse | Dig overlap p99, EXAMM - 2 / - 4 |
|---|---:|---:|---:|---:|
| Straight, 12 slats | 18.01 | 26.21 | 93.43% | 0.977 / 0.971 mm |
| Tilted, 7 slats | 25.87 | 37.17 | 93.62% | 1.091 / 1.109 mm |

All eight trials retained every grain and recorded zero contact-cache overflows. EXAMM - 4 cost about 44–46% more GPU time than EXAMM - 2. It lifted fewer grains above 75 mm on both paths. During the tilted dig about 102,000 pairs still overlapped by more than half the sum of their radii. This is a substantial numerical error. The same count fell to 2–5 after the hold. Overlap p99 is computed among overlapping pairs. The single-sphere tests detected no lateral free-fall acceleration or upward creep on the stationary rail.

### TRACE comparison

The [paired TRACE runs](Check/target.csv) used the installed simulator and reversed solver order on the repeat. EXAMM - 4 used 5.2% more GPU time on the straight path and 36.1% more on the tilted path than the current TRACE scene with Auto substeps. TRACE also showed substantially less penetration during the dig. See the [EXAMM - 5 proposal](../../Documentation/EXAMM-5.md) for the 30% improvement target and how to compare physics accuracy.

## Limits and next experiment

Training windows last 128 µs. The simulator takes steps of about 2,083 µs and uses an implicit, bounded response plus geometric projection. The network never replaces contact detection, the 3D spring or boundary resolution. The training set uses simplified tools, spherical dry material and synthetic coefficients. Some sequences begin mid-contact, and the shear labels omit the transverse component. Rolling resistance changes DEM trajectories without a separate learned torque target. The simulator uses a single density. Neither the force benchmark nor the full-bed scoop test calibrates the model against physical litter.

The next experiment should measure net impulse over a complete simulation step, using fresh packings and full vector shear histories. Measure memory traffic and the costs of lookup, rotation and integration separately before attributing frame time to inference. Compare severe compression at equal time budgets.

## Build

Run `./Tools/Build-EXAMM4.ps1 -Compiler clang++.exe -Check` from the project root to rebuild only 07 and run the full-bed comparison. See [development](../../Documentation/Development.md) for the Unity build and [evolution](Evolution/README.md) for training and model replay.
