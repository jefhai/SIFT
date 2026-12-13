# 04 · EXAMM - 2

The current GPU kernels use [tapered scoop contacts and bounded support](../../Research/ScoopWalls/Regression.md). Earlier measurements below describe the original build at `aaa92d75`.

Choose **EXAMM - 2** with **4** or **Enter** in the Sift menu. Use **Esc** and **3** to run the original EXAMM against a fresh copy of the same bed. Both use all 1,850,398 grains. The fourth scene loads its own EXAMM2.dll and five compute shaders. The pre-existing DLLs are unchanged.

## What this experiment tests

The [resting contact study](../03-EXAMM/ContactLab/resting/README.md) found that a normal stiffness model could support a stack, but an unconstrained shear prediction could let grains slip. This scene uses **genome 947 from seed 5167** plus a stored displacement in the contact plane. The [frozen weights and exported replay](../03-EXAMM/ContactLab/resting/results/slope-5167/) remain available for comparison. The analytical components of this model impose important physical constraints. The network receives material coefficients, including stiffness, as inputs.

The training fixtures used 2 µs steps. The simulator advances at 1/480 s, about 1,042 times longer. A direct multiplication of the laboratory forces by this interval can generate enormous velocity changes. [Contacts.hlsl](Contacts.hlsl) uses the trained outputs in a coarse-step contact law. The results from the small fixtures cannot be transferred directly to the simulator.

1. The GPU predicts each awake grain's free motion including gravity. All grains, including sleepers, enter the neighbour grid. A moving scoop or disturbed support can wake grains.
2. Every overlapping neighbour of an awake grain goes through [Genome.hlsl](Genome.hlsl). The inputs use canonical radius order by particle ID, reduced mass, predicted compression, approach speed, slip speed and the material parameters. Compression is clipped to 44 µm for inference. The geometric solve still sees the entire penetration. Material settings use 220 and 121 N/m for normal and tangential stiffness, damping ratios 0.15 and 0.065, and friction 0.56.
3. For first output y, the estimated stiffness is k = 205 + 180 y N/m. With reduced mass m, free overlap δ, separation speed v, damping c and interval h, the implicit normal correction is max(0, h(kδ − cv)/(m + hc + h²k)). Most overlap recovery is positional. Only a limited portion enters the velocity correction to reduce repeated impulses from multiple neighbours. The legacy deep-penetration guard is retained.
4. Each active directed pair has three network values and a 3D shear displacement. The displacement is projected into the current contact plane. The second network output selects damping within half to one and a half times nominal. The solver updates tangential motion implicitly and caps the impulse by the friction budget. Sliding corrects stored spring displacement. Network state resets after separation or waking from sleep.
5. [EXAMM2.cpp](EXAMM2.cpp) also retains the original basket-occupancy controller for extra near-scoop projections. This forecast assists scheduling and is independent of the contact network.

## Memory and diagnostics

The new contact cache has two banks, each with 2,048 partitions of 1,280 four-contact blocks. Each grain owns a list of blocks. A step reads the last bank, matches by neighbour ID and writes the next bank. This prevents a new neighbour from inheriting the state of a previous one. The fixed-size buffer uses about 668 MiB including headers. It is allocated only for this scene. A full partition still evaluates its excess contacts but cannot retain their histories. **History kept** is the fraction of evaluated directed contacts that found prior state. Newly touching grains naturally lower the fraction. The Contacts export also reports sliding and allocation misses.

The HUD reports directional evaluations over the last sampled eight-step interval. Two awake grains can each evaluate their side of the same contact. **Zone** and **+100 ms** are measured and predicted mass inside the basket volume. Neither is a measurement of contact force.

## Verification

The [D3D11 parity test](Parity.cpp) checked 2,048 updates against the CPU export using held-out traces. Maximum absolute differences were 2.97 × 10⁻⁷ or less in raw stiffness output and 3.38 × 10⁻⁷ or less in raw shear output. All 28 matched-input history pairs were distinguishable. Dirty births and replays returned the same predictions as fresh histories. This check covers the network before the timestep adaptation.

The [native DLL host](Smoke.cpp) loads both versions in one process. In the [recorded stroke](Stroke.txt) it used 12 slats, 184 frames of eight steps each and one additional simulated second holding the final release pose. The original and new scene started at mean height 25.321 mm. All readbacks preserved the radii and stayed finite. Both reset to the initial bed byte for byte.

| Measurement in this run | EXAMM | EXAMM - 2 |
|---|---:|---:|
| Grains above 75 mm at frame 101 | 11,020 | 11,117 |
| Mean height after release, mm | 24.650 | 24.754 |
| Mean height after the hold, mm | 24.454 | 24.598 |
| RMS movement over the last eight steps, mm | 0.0491 | 0.0487 |
| Grains moving more than 0.1 mm over those steps | 36,508 | 28,743 |
| Wall time for stroke plus hold, seconds | 2.778 | 5.014 |

The new solver reported no cache overflow in this run. Both models still had moving particles. These are single-run diagnostics on the development GPU, including CPU work and readbacks. Neighbour traversal order and wall time can vary. The extra cost is substantial. No real-litter accuracy or real-time guarantee follows from this test. Current limits include sleeping contacts losing history, approximate rotation of the shear vector, no individual angular velocities, and residual compression during deep digging.

## Dense 3D follow-up

The [rotating grain study](Dense3D/README.md) replays this solver with angular velocities, changing contact normals and persistent shear. Across 48 full-bed trials, the experimental solver showed more net displacement during the hold and higher GPU cost. The [offline report](Dense3D/results/Comparison.html) includes a separate memory audit and cross-sections from the actual GPU data. All experimental shader paths require a test define. The deployed scene retains the original kernels.

## Reproduce from the Sift project root

```powershell
./Tools/Build-EXAMM2.ps1 -Compiler clang++.exe -Check
./Approaches/04-EXAMM-2/Smoke.ps1 -Compiler clang++.exe -Stroke -AlsoLegacy
```

The first command rebuilds only the new scene's payload, checks model parity and runs the shorter lifecycle test. The second compares the longer stroke and hold. Follow the [Unity build and validation instructions](../../Documentation/Development.md) to refresh the Windows executable. The original [research methods and references](../03-EXAMM/ContactLab/resting/Methods.md) describe the training, force scaling and selection rule.
