# EXAMM - 6 · Response to moving solids

[Search](Search.cpp) · [Training inputs](Dataset.py) · [Fitness and shader export](Surface.h) · [Selected genome](winner.json) · [Frozen models](Winners) · [Audit](Audit.py) · [Paired comparisons](Results/paired.csv)

The deployed resolver shares **63 active parameters and two delta-RNN memory values** across contacts. Weights are fixed at runtime. Only the memory values belong to an individual grain and surface. [Genome.hlsl](Genome.hlsl) contains the selected network from seed 8597, candidate 83. [Blind.hlsl](Blind.hlsl) contains a separate search winner from seed 6101, candidate 80. [Stub.hlsl](Stub.hlsl) returns unity gains for integration tests.

## What changed on unseen examples

Each model saw the same 2,142 prescribed intervals in 180 episodes across 30 test simulations. Per row we compare normal impulse and the magnitude of tangential impulse with their high-resolution targets. The combined score averages the Euclidean length of those two errors. All three columns are in nanonewton seconds. This metric discards tangential direction.

| Model | Normal MAE | Tangential MAE | Combined |
|---|---:|---:|---:|
| Analytical gains of one | 357.82 | 74.04 | 369.52 |
| Independently trained with three geometry inputs masked | 337.64 | 64.97 | 347.51 |
| Geometry enabled | 298.57 | 60.51 | **308.32** |
| Same winner, half-precision history | 298.57 | 60.51 | 308.32 |
| Same winner, mask geometry after training | 393.96 | 85.27 | 407.94 |
| Same winner, reset history every step | 298.48 | 60.39 | 308.25 |

* Geometry reduced combined error against the independently trained masked model by **11.28%** overall and **9.35%** on the two unseen shape families alone. All three matched search seeds favored geometry. The selected model lost to the masked winner on cases 081 and 086.
* Against unity gains, error fell **16.56%** overall and **13.48%** on unseen shape families. Case 086, a push through diagonal slots, regressed from 344.07 to 355.87.
* Memory reuse changed the result by −0.021% improvement compared with resetting every row. Its 95% bootstrap interval spans −0.116% to +0.069%. The test gives no evidence of a memory benefit. A separately trained stateless competitor would test whether either memory cell earns its cost.
* [Results/paired.csv](Results/paired.csv) gives percentile intervals from 10,000 paired resamples of complete cases, seed 51. Each case retains all its rows. Intervals describe variation across this case set, conditional on the frozen models. The unseen shape set has 24 cases and 1,817 rows. The unseen motion set has eight cases and 447 rows. Both criteria apply to just two cases. These overlapping subsets cannot be added together.
* [Results/heldout.csv](Results/heldout.csv) and [Results/cases.csv](Results/cases.csv) include every search seed. The energy column estimates the difference in isolated kinetic energy changes in the instantaneous wall frame, assuming opposing shear. Normal path and excess depth integrate signed impulse error over windows of up to eight rows. Inputs stay on the recorded reference trajectory. Full-bed dynamics, stability, geometry detection, speed and any comparison to TRACE require separate tests.

## Limits of the decoder

For radius `r`, mass `m`, approach speed `u`, slip speed `s`, friction `mu`, timestep `dt` and compression `d=max(0,-gap)`, the network predicts two bounded outputs `x,y`. The analytic decoder works in velocity units before multiplying by mass.

```text
B = max(0, 1.035 u + 0.10 d / dt)
C = max(0, u + sqrt(u² + 220 d² / m))
N = min(C, B (1 + 0.35 x))
T = min(mu N, (s / 3.5) (1 + 0.50 y))
```

The audit applies this formula to every recorded interval, including near misses. The live shader also checks geometric projection before applying any impulse. The audit measures only the resolver with the interval inputs provided by the dataset.

Even perfect row-specific choices of both gains produce at least **273.81 nN·s** combined error on these inputs. This implies a ceiling of **25.90%** improvement against the analytical row baseline under these exact constraints. It imposes no bound on frame time or performance against other solvers. [Results/limits.csv](Results/limits.csv) shows 1,321 targets outside the attainable set to within 1e−15 N·s. A zero normal base or cap rules out 138 positive reference impulses. Conversely, 478 zero-label rows have a strictly positive minimum normal response. These two groups account for 28.43 and 116.17 nN·s of the total error floor. The cap alone lies below 669 target normal impulses. That count can overlap the others.

The oracle diagnostic uses the test labels only after model selection. For each feasible normal impulse, the closest tangential impulse is the target clamped between the lower and upper shear gains, each clipped by the Coulomb limit. The optimum lies at a normal endpoint, a change of slope, or the closest point on a horizontal or friction-limited line segment. [Audit.py](Audit.py) checks all such points. An independent grid of 12,001 normal gains gave 273.80936 compared with 273.80926 analytically.

A useful follow-up would model the fraction of each interval actually in contact, including delayed impacts and separations. The solver could account for work from the moving boundary and compressive neighbours during that interval while preserving an explicit energy budget. Check the geometry gate separately before attributing any of the false pushes to the simulator.

## Inputs and search

The [manifest](../Data/manifest.csv) assigns complete simulations to training, validation and test. The search used 3,125 training rows and 1,054 validation rows. [Winners/sequences.csv](Winners/sequences.csv) records the selected episode ordinals. Selection balances singleton and longer episodes where possible, retaining up to ten episodes per training case, sixteen per validation case, and the first sixteen intervals per selected episode. Every test episode is replayed in full. [Results/inputs.csv](Results/inputs.csv) fingerprints all 96 contact files.

The network receives the following pre-interval scalar features in order. Raw inputs are SI units. The mask sets slots 3, 6 and 8 to zero throughout both optimization and replay. The blind network retains local kinematics and crowding, which can indirectly encode shape. Both arms use identical analytical geometry and decoding.

| Slot | Value |
|---:|---|
| 0 | Grain radius divided by 0.0016 |
| 1 | Interval duration times 480 |
| 2 | Solid friction coefficient |
| 3 | Signed surface gap divided by radius, clipped to ±2 |
| 4 | Approach speed times 3, clipped to ±3 |
| 5 | Slip speed including grain spin, times 3 and capped at 3 |
| 6 | Vertical component of the surface normal |
| 7 | Angular speed of the solid times 0.15, capped at 3 |
| 8 | Nearby opening width divided by 0.010, capped at 2 |
| 9 | Neighbour count divided by 8, capped at 2 |
| 10 | Sum of relative overlaps times 4, capped at 2 |

[Train.py](Train.py) uses the pinned [EXACT implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) through the [existing fitness build](../../03-EXAMM/ContactLab/fitness/Build.ps1). Its small CSV initializes inherited input names only. Actual training and validation use variable-length chronological sequences. Supervised targets invert the feasible impulse correction, clip to the supported output range and use a neutral correction if the base is zero. Stochastic backpropagation selects weights within each candidate. The best validation MSE must agree with an independent replay within 1e−7.

Each arm used seeds 6101, 7393 and 8597. Each seed used one worker, two islands of six, 96 proposals, eight backpropagation iterations, two mutations and delays of one step. The search allowed simple, UGRNN, MGU, GRU and delta nodes. Eligibility requires one or two state values, at most 76 active parameters and representable delayed inputs. The shared emitter can reconstruct constant radius and friction. Dynamic slot delays other than 3–5 require unsupported storage and are excluded. Of 576 proposals, 477 were timed and 291 met all deployment constraints.

The validation objective below directly determines insertion and final selection. Each `candidates.csv` logs the terms and the current best ID. The lowest eligible validation score across the three runs in each arm was frozen before the test split was opened.

```text
loss = normal + shear + 0.25 energy + 0.10 drift + 0.10 penetration + 0.15 rest
     + 0.00002 state_words + 0.000001 parameters + 0.000005 transcendentals
     + 0.00008 gpu_us + 0.000012 traffic_us
```

Normal and shear use absolute impulse errors divided by mass. Energy uses the absolute difference of isolated work per mass. Drift and penetration divide absolute and positive normal-path error by interval duration. Rest uses mean absolute normal error per mass where both approach magnitude and slip are below 0.015 m/s. The coefficients set a heuristic ranking across terms with different units.

## GPU measurements and verification

With `--measure-gpu`, each compatible proposal compiles to an isolated Direct3D 11 shader. A dispatch covers 131,072 slots repeating eight resident validation histories over 64 steps. The cost uses GPU timestamps per dispatch, with one warm-up sequence and three timed sequences. The search rejects a CPU/GPU raw output discrepancy of 0.001 or greater. Selected timings were **5.071 µs** for the aware model and **4.429 µs** for the blind one. They exclude feature collection, collision detection, response decoding and the remaining solver. Timing noise can change future searches.

The copy probe alternates two 128 MiB buffers. The score uses the estimated time for `131072 × (52 + 8 × state_words)` logical bytes at the measured copy rate. This proxy represents uncached float inputs, outputs and history. Feature reuse and half-precision storage at runtime make physical traffic different. No DRAM counters were recorded.

The CPU audit reloads every binary, verifies its SHA-256 and regenerates the shader byte for byte. It compiles the selected HLSL expressions with C++ float syntax and replays both full and half-precision stored history. [Results/parity.csv](Results/parity.csv) gives peak absolute gain deviations of 2.82e−7 or less in float and 8.59e−5 or less with packed state.

## Reproduce

From the Sift root, use x64 LLVM-MinGW clang++, CMake, mingw32-make, the pinned checkout in `Research/exact`, Python 3.12 and NumPy 2.3.5. Use fresh output directories. The first two commands build and check the archived models without GPU use. The remaining commands run a fresh GPU-scored search and audit its winners. Omitting `--measure-gpu` disables both hardware cost terms.

```powershell
./Approaches/09-EXAMM-6/Evolution/Build.ps1 -Compiler clang++.exe
python -B ./Approaches/09-EXAMM-6/Evolution/Audit.py ./Checks/WallBuild/Wall.exe clang++.exe ./Checks/WallAudit
python -B ./Approaches/09-EXAMM-6/Evolution/Train.py ./Checks/WallBuild/Wall.exe ./Checks/WallSearch --measure-gpu
python -B ./Approaches/09-EXAMM-6/Evolution/Audit.py ./Checks/WallBuild/Wall.exe clang++.exe ./Checks/NewWallAudit ./Checks/WallSearch/Winners
```
