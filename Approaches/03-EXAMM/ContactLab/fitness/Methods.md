# How EXAMM selects contacts

The aim is to improve what a trained network does to two moving grains. The trial compares two ranking rules at equal training budget. The measurement code runs in both arms. Only the ranking rule changes. [Literature and research question](Literature.md) · [Candidate scoring](Search.cpp) · [GPU code](Device.h)

## Design

The source is the same local [EXACT checkout](../../../../Research/exact/) as the earlier [contact experiments](../README.md), commit `16c19994e5cab1869fd50ec7b2a78edc62af8b32`. [Build.ps1](Build.ps1) makes separate copies of the build inputs under the specified build directory. It adds a transient `selection_score` to the derived genome class, propagates it during population copying, and routes the existing fitness accessor through it. New children with unset validation loss keep the upstream untrained sentinel. The checkpoint format remains unchanged. Binary files retain the original force validation MSE. The official selection scores are in the candidate CSV files. Upstream source files remain unchanged.

Each seed (3037, 5167, 7919) starts one search per rule. The starting rule alternates across seeds. The same seed sequence replaces wall-clock seeding in the derived build. A single coordinator requests and inserts candidates in batches of four, in generation order. Four CPU workers train candidates in parallel. Device timings serialize on one D3D11 context. The search budgets exactly 1,000 **trained** candidates per run. EXACT also counts untrained placeholders during island initialization. The driver sets the internal ceiling higher to prevent early termination. It records a new row after every insertion attempt and checks that the population champion matches the best selection score seen so far.

The [reference data](../reference/README.md) contain 36 training histories, eight validation histories and eight separate force tests, each 64 observations. The 11 current features predict normal and tangential force at the same step. All runs use 20 backpropagation iterations, three islands of eight genomes, two mutations, and simple tanh, UGRNN, MGU, GRU and delta cells. As in the [depth-limited study](../short/README.md), delayed edges span one sample. Gates can carry information much longer. Weight fitting and within-candidate epoch choice use the original supervised objective. Physics and cost affect selection **between candidates**, after fitting their weights and before insertion into the islands.

## Scoring

- **Force only** minimizes F, the sum of the two validation mean squared errors in normalized force units. Each component uses a 32 mN scale.
- **Physics** minimizes the following dimensionless score.

```text
J = 1000 F + 2.5 E + 2 P + 2 S + 2 G + 0.04 min(U, 40)
```

E measures energy loss against a dissipative analytical collision, with an added penalty for exit kinetic energy above the incoming value. P measures relative error in maximum overlap. S measures departure in exit speeds, spin and contact time. G is the number of exit energy gains divided by 12 validation impacts. Each failed impact contributes five to each of E, P and S before averaging. [Physics.md](Physics.md) defines the thresholds, units and equations. Energy loss through friction and damping is expected. The reference addresses excessive dissipation as well as energy creation.

U is measured GPU microseconds per update of 131,072 resident pairs. The 40 µs cap limits outlier influence. These weights are design choices fixed for the six full runs. A typical force MSE near 0.001 contributes one point, a 10% overlap error contributes 0.2 and a 5 µs time contributes 0.2. One extra energy gain adds 1/6 point in addition to its magnitude penalty. A single preferred set of weights cannot represent every speed and accuracy trade-off.

## Direct hardware measurement

Each candidate has its own generated float32 compute shader with fixed weights. The kernel reuses [the replay layout](../gpu/README.md), substituting the **validation** traces. It holds independent state for each of 131,072 slots but repeats only eight input sequences. Constant material features need no state history. Force and memory remain local to each pair. Between dispatches, a cyclic offset changes lane order. The host compares all 512 replayed force pairs to a double-precision [CPU evaluator](Network.md). A discrepancy of 0.001 or more in scaled units receives a prohibitive score in both arms. The CPU replay must also reproduce the original validation MSE.

On this RTX 5070 Ti, U is the median GPU timestamp duration per step over three measured 64-step sequences after one warm-up. D3D11 disjoint samples are discarded. The post-selection audit repeats the measurement over seven sequences using the separate test histories. Training times include shader compilation. The kernel measurement excludes compilation, feature production, pair discovery, contact tracking, integration, readback and rendering. Repeated runs can diverge when clock speeds, GPU contention or floating-point ordering change.

## Audits

[Verify.cjs](Verify.cjs) recomputes every score and running winner, checks the input hashes and verifies each saved genome's ID, validation error, parameter count and digest. [Analyze.cjs](Analyze.cjs) removes each term from J in turn and recounts pairwise ranking reversals on the logged candidates. This is a sensitivity check. A fresh search without the term would explore a different population.

After each run has supplied its winner, [Audit.cpp](Audit.cpp) measures every finalist on the eight held-out force histories and two free-impact suites. The primary comparison uses a fresh suite with 64 new parameter draws and mirrored velocities and spins, 128 impacts in all. The original 128-impact series provides continuity with the older work. [Sustained.cpp](Sustained.cpp) tests static loading separately. These scenarios cannot certify a stable dense bed. A candidate may separate cleanly yet fail to settle. Comparisons reuse the same cases across models. Three search seeds and 64 mirrored impact configurations do not supply hundreds of independent measurements.

## Reproduce on Windows

Use PowerShell 7, CMake, LLVM-MinGW clang++ with mingw32-make, Node.js 18 or later and a D3D11 GPU. Keep the pinned source checkout under Research/exact. Run from this folder. Choose new output names for each trial.

```powershell
$checks=[IO.Path]::GetFullPath("$PWD/../../../../Checks")
$build=Join-Path $checks 'FitnessBuild'
./Build.ps1 -Build $build
node Run.cjs "$build/Fitness.exe" "$checks/paired-repeat" 1000 3037 5167 7919
./Finish.ps1 -Build $build -Search "$checks/paired-repeat" -Archive "$checks/paired-review"
```

The original comparison is under [results](results/). To recheck its logs and rebuild the offline report, use `node Verify.cjs results`, `node Analyze.cjs results` and `node Report.cjs results`. For a fresh hardware measurement of the same genomes, pass `-Search ./results` to Finish.ps1 with a new archive destination. Use `-Reuse` on Build.ps1 only when the derived libraries already match the current build script and upstream revision.
