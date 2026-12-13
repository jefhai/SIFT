# EXAMM - 5 contact impulse study

[Search](Search.cpp) · [Loss and export](Impulse.h) · [Teacher](../Teacher/README.md) · [Frozen deployment](Winners/Small/winner.json) · [Shader](Winners/Small/Genome.hlsl) · [CPU results](Results/heldout.csv) · [Closed-loop trials](Results/rollouts.csv)

## Result

Selection used a held-out validation split. The minimum score across six searches was 0.937629 for **Blend-5021, genome 51** with 54 active parameters and two UGRNN memory cells. One set of weights serves every active contact. Each directed pair stores the two memory values with the tangent spring and prior normal. The deployed half-precision memory accounts for four bytes of learned state.

The [blind replay](Results/heldout.csv) uses all 2,258 pair intervals from 888 episodes in 33 previously unseen test folders. Error is the mean Euclidean distance to the DEM impulse in the transported normal and two shear directions. Units are nanonewton seconds. The three-seed rows average the three separate winners or controls.

| Predictor | Normal MAE | Tangential vector MAE | Total vector MAE |
|---|---:|---:|---:|
| Analytical | 1,207.89 | 253.34 | 1,246.46 |
| Teacher | 1,186.92 | 249.10 | 1,224.98 |
| Fixed two-unit GRU | 1,188.01 | 250.54 | 1,227.02 |
| EXAMM trained on DEM | 1,184.22 | 250.45 | 1,223.74 |
| EXAMM trained on blended targets | 1,184.18 | 249.32 | 1,222.54 |
| Selected network with half-precision state | 1,184.23 | 248.83 | 1,222.15 |

The selected model reduced total vector error by **1.95%** against the analytical control. The mean change from distillation was about 0.10% across three paired seeds, too small to establish a general advantage. See the [per-case errors](Results/cases.csv). Full-step scoop corner case 118 alone reached 10,415 nN·s mean error. All models returned zero for 630 intervals with positive reference normal impulse. The permitted gains cannot create an impulse from a zero analytical response. Other grains and the moving tool can create new compression inside a single interval.

## Training

The [indexed corpus](../Data/README.md) contains independent local fixtures with 1/480, 1/960 and 1/1,920 second intervals. [Samples.py](Samples.py) selects up to eight episodes per training simulation and ten per validation simulation. It samples evenly within single-step and longer histories, then fills remaining slots from the unselected episodes. Each selected episode begins at step zero and keeps at most 16 intervals. [sequences.csv](Winners/sequences.csv) maps the resulting 2,057 training and 1,028 validation intervals to their numbered inputs. All splits operate on entire folders. Test scoring skips subsampling and truncation.

[Train.py](Train.py) runs the upstream [EXACT EXAMM implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) using the existing [fitness build](../../03-EXAMM/ContactLab/fitness/Build.ps1). EXACT receives a small CSV describing its inherited field names. All training and validation calls use the actual variable-length series in train.txt and valid.txt. Raw inputs are SI. At positions 0 through 10 they are transformed as follows.

```text
ra/0.0016, rb/0.0016, reduced_mass/0.000013,
min(2, 8 * max(0, depth) / dt), clamp(4 * approach, -3, 3), min(3, 4 * slip),
kn/300, kt/300, zn/0.25, 480 * dt, friction
```

Radii are ordered by particle ID. Approach is positive when closing. Slip includes spin. The inherited field called zt at slot 9 now carries the time interval. The tangential damping ratio zt is used in the analytical trial impulse. Genomes with delays from slot 9 are excluded because the inherited exporter recomputes fixed material inputs, and a pair can change interval at runtime.

Each trained network emits two tanh outputs a and b. The normal scale is 1 + 0.35a. The tangent scale is 1 + 0.50b. Let u be approach, d nonnegative initial depth, m reduced mass, v surface slip vector and ξ the two-component initial shear spring.

```text
base = m max(0, 1.25u + min(0.08, 0.20d / dt))
cap = m max(0, u + sqrt(u² + kn d² / m))
Jn = min(cap, base * (1 + 0.35a))
mt = m / 3.5
drag = kt dt + 2 zt sqrt(kt m)
trial = -mt dt (kt ξ + drag v) / (mt + dt drag)
Jt = project_to_disk(trial * (1 + 0.50b), friction * Jn)
```

The target normal gain is the capped DEM response divided by base. Tangential gain projects the two-component DEM impulse onto trial. The inverse maps are clipped to the tanh range, with neutral targets at vanishing denominators. Thus the learned output can scale the two-dimensional shear vector but cannot choose an independent shear direction. The deployed solver additionally accounts for finite lever arms, limits tangential energy, resolves boundaries and applies a positional correction.

The two arms each ran three seeds with 96 genomes per seed, two islands of six, two mutations and eight stochastic backpropagation iterations per genome. Each run allowed simple, UGRNN, MGU, GRU and delta cells with one-step delays. The search logs every one of the 576 proposals in the six [winner folders](Winners). Eligibility requires one or two state floats, at most 76 active parameters and a compatible delay layout. The exported CPU evaluator reproduces the native genome validation MSE to within 10⁻⁷ for every candidate.

[The loss](Impulse.h) combines mean normal and shear errors per unit reduced mass, 0.25 times the mean absolute pair kinetic-energy change error per unit mass, 0.10 times each of absolute and positive normal displacement error divided by dt, and 0.15 times normal error per mass in slow contacts. For the path terms, integrate the difference in normal impulses with common external motion and restart after eight intervals or at separation. The slow set requires approach magnitude and slip below 0.015 m/s. The numerical weights are engineering choices across different units. Size penalties are 0.00005 per state float, 0.000002 per parameter and 0.000006 per tanh or sigmoid operation.

This search used the CPU. [Follow-up timings](Hardware/README.md) cover all six frozen candidates. The gpu_us fields are empty. There was **no measured GPU contribution to these winners**. For a separate hardware search, add `--measure-gpu` to **both** training calls. The [D3D11 kernel](Measure.hlsl) then measures raw network inference on 131,072 slots repeating eight cyclic 64-step validation histories, taking a median of three after warm-up. Each genome must pass CPU/GPU comparison, and the score adds 0.0001 per microsecond. This microbenchmark excludes neighbour discovery and integration. The [whole-solver check](../Check/README.md) is necessary to assess the target against the installed TRACE scene.

## Independent closed-loop check

[Rollout.cpp](Rollout.cpp) initializes positions, rotation and springs once from the input and frame-zero memory. It advances the held-out 3D patches without correcting the simulated state from the reference. It uses the reference fixture geometry and forcing, one coarse semi-implicit drift, common Jacobi relaxation, transported shear springs and analytical wall impulses. Each run compares either the learned correction with two half-precision memory values or neutral gains. There is no sleeping, adaptive subdivision, GPU grid or Unity physics in this diagnostic. The test uses six advances for impacts and sixteen for other patches. It measures short trajectories.

The unweighted mean of the 33 per-case positional RMSEs fell from **0.909 mm to 0.766 mm**, a 15.7% reduction. The learned variant improved 32 of 33 cases. Full-step dense case 070 regressed from 1.474 to 1.505 mm. Mean vector impulse MAE fell from 1,168.89 to 1,113.79 nN·s and shear error from 229.66 to 220.37 nN·s. Only 11 of the 33 individual shear comparisons improved. These are case-weighted world-space diagnostics at reference pairs, using the initial reference normal to resolve the shear residual. The contact replay table above is row-weighted in transported contact coordinates.

**Energy and overlap remain unresolved.** With applied body and wall work included, inferred dissipation was negative in 22 analytical and 20 learned runs. Inferred dissipation equals initial kinetic and elastic energy, plus applied work, minus final kinetic and elastic energy. The coarse projection leaves deep overlaps, especially in loaded columns, and some moving-wall reactions differ greatly from DEM. The resulting elastic energy is incompatible with the reference. No full-bed stability or speed claim follows from this CPU study.

[Audit.py](Audit.py) reloads the binaries, regenerates each HLSL file and verifies identical bytes. [Replay.cpp](Replay.cpp) compiles the selected shader function as C++ float arithmetic after mapping HLSL reference syntax and literals. [Maximum scale discrepancy](Results/parity.json) against the double-precision genome was 1.96 × 10⁻⁷ with float memory and 1.59 × 10⁻⁴ with half-precision carried state. This checks the export and packing approximation independently of GPU execution.

## Reproduce

Run from the project root with x64 LLVM-MinGW clang++, CMake, mingw32-make, the pinned EXACT checkout in Research/exact and Python 3.12 with NumPy 2.3.5 and PyTorch 2.15 CPU. Use new output directories. The first two commands build and audit the frozen networks. The remainder train a fresh set in Checks without touching the installed simulator.

```powershell
$e = './Approaches/08-EXAMM-5/Evolution'
& "$e/Build.ps1" -Compiler clang++.exe
$exe = './Checks/ImpulseBuild/Impulse.exe'
python -B "$e/Audit.py" $exe clang++.exe ./Checks/Frozen5
python -B "$e/../Teacher/Fit.py" ./Checks/Controls5
python -B "$e/Train.py" $exe ./Checks/Hard5
python -B "$e/Train.py" $exe ./Checks/Blend5 --teacher ./Checks/Controls5/targets.npz
python -B "$e/Freeze.py" ./Checks/Hard5 ./Checks/Blend5 ./Checks/Winners5
python -B "$e/Audit.py" $exe clang++.exe ./Checks/Replay5New ./Checks/Winners5 ./Checks/Controls5
```

The selected topology can change when the hardware timing option or toolchain changes. The shipped weights and input checksums are archived so that evaluation does not require repeating the search.

## After full-bed validation

[Results with the new decoder](Results/stabilized.csv) use the same 33 test cases and unchanged genome. Audit.py runs Rollout.exe twice. The default reproduces the original CSV byte for byte, and the second invocation uses `--stabilized`. This changes the normal response to match the deployed analytical closing-speed term, bounded learned rebound and additional separation for severe pre-existing compression. It retains the same symmetric CPU Jacobi integrator, initial conditions, body forces, contact memory and stationary or moving walls. The test isolates the normal rule and omits the local GPU projection and sleep logic. These cases have already been inspected. A new blind set is needed before drawing a generalization claim.

[Interpretation and full-bed comparisons](../Results/README.md)
