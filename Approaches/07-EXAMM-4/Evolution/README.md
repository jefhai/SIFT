# EXAMM - 4 evolution

[Candidate scoring](Fitness.h) · [Search](Search.cpp) · [Training set builder](Run.cjs) · [Frozen-model audit](Audit.cpp) · [Results](Results/heldout.csv) · [Per-case errors](Results/families.csv)

## What was optimized

A [59,139-parameter teacher](../Teacher/README.md) predicted the force history of each training contact. We ran two separate populations using [EXACT](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32), the EXAMM implementation at commit `16c19994e5cab1869fd50ec7b2a78edc62af8b32`. The [existing build](../../03-EXAMM/ContactLab/fitness/Build.ps1) applies the local fitness and Windows changes to a separate source tree. The original checkout is unmodified.

| Stage | Candidates | Seed | Eligible parameters | State floats | Selected genome |
|---|---:|---:|---:|---:|---|
| [Medium](Winners/01-Medium/winner.json) | 560 | 7247 | 52–105 | 2–3 | 513 with 73 parameters and two floats |
| [Small](Winners/02-Small/winner.json) | 720 | 8209 | 1–72 | 1 | 654 with 37 parameters and one float |

Each run uses four workers, three islands of eight, 20 backpropagation iterations per genome, one-step delays and a choice of simple, UGRNN, MGU, GRU and delta nodes. The second population has strictly smaller parameter and state limits. Its [selected network](Winners/02-Small/Genome.hlsl) feeds the previous scalar shear output into both current outputs through recurrent connections. This is a simple recurrent network. A gated cell is optional. The two `candidates.csv` files contain every score, including infeasible proposals.

## Training targets

The [manifest](../Data/manifest.csv) records the split before any windows are selected. The teacher sees every training contact. For tractable evolution we use four 64-tick windows evenly spaced by index per training simulation with contacts (128 windows) and two per validation simulation with contacts (32 windows). The four airborne cases have no contact labels. The [input log](Winners/02-Small/inputs.csv) maps every exported sequence and SHA-256 to its numbered simulation and contact ID. No validation or test contact receives a teacher target.

The first search mixes 70% DEM and 30% teacher **force** on training histories. With overlap δ, known normal stiffness k, reduced mass m and damping c = 2ζ√(km), the normal target approximates the stiffness correction needed to reach the blend. The derivative of kδ + cv with respect to k is floored at 5 µm. The correction is zero on unilateral zeros or saturated normal inputs and limited to ±20 N/m elsewhere. The shear target is the signed fraction of the blended friction limit with a small denominator floor. The second search mixes these structured targets with 15% of the medium winner's raw outputs on the same training sequences. Parameter optimization uses output MSE. Validation targets use zero stiffness correction and the original DEM shear fraction.

The [GPU decoder](Structured.hlsl) and CPU use the same transformation. With tanh outputs a and b, the normal stiffness is max(25, k + 20a) in N/m, normal force is the nonnegative spring and dashpot response, and signed shear is b μ Fn. This keeps tensile forces out and enforces the Coulomb limit. The [runtime solver](../Contacts.hlsl) further constrains damping and integrates a transported vector spring at a much coarser time step.

## Evolutionary fitness

EXAMM ranks trained genomes by the following weighted sum. Lower is better. The coefficients are experimental choices, held fixed within the expanded search.

```text
1000 × validation force MSE
 + 2 × normalized axial trajectory RMSE
 + 2.5 × energy error
 + 2 × penetration error
 + 2 × separation stability error
 + 2 × fraction of impacts with energy gain
 + 4 × resting-load loss
 + 0.045 × measured inference µs
 + 0.025 × estimated streaming µs
 + 0.035 × recurrent floats
 + 0.001 × active parameters
```

- Compare both normalized force outputs to the original validation DEM values. One force unit is 0.032 N. The trajectory term integrates two independent axial paths for 768 steps at 2 µs across 12 selection impacts. It measures compression, rebound and subsequent flight.
- The [impact evaluator](../../03-EXAMM/ContactLab/fitness/Impacts.h) compares final kinetic-energy ratios, peak penetration, separation velocities, spin and duration to reference impacts. It penalizes excess energy and failed trials. The [load evaluator](../../03-EXAMM/ContactLab/resting/Loads.h) tests eight sustained loads with penalties for displacement, velocity, reopened contacts and failure to settle.
- Every candidate runs on a GeForce RTX 5070 Ti through D3D11. GPU timestamps cover 64 dispatches per sample with 131,072 resident contact slots repeating eight histories. Discard the warm-up and take the median of three samples for selection and seven for audit. Compilation, transfers, pair lookup, rendering and the full solver are outside the timing interval.
- Bandwidth is calibrated by alternating two 128 MiB GPU buffers for seven timed copies after a warm-up. Estimated streaming µs equals 131072 × (52 + 8 × recurrent floats) / (1000 × measured GB/s). This models logical feature, output and history traffic. Repeated features can stay cached. This estimate can exceed the measured time. It is a regularizer, not a hardware counter for the simulator.
- Out-of-budget proposals incur a penalty of at least 1,000. A normalized CPU/GPU discrepancy of 0.001 or greater incurs a penalty of at least one million. Either proposal may generate mutations. The exported winner must be feasible.

## Audit and limitations

The [frozen audit](Results/heldout.csv) replays 22,912 test contact rows, 128 independent impact probes and 56 sustained loads per model. It also regenerates the shader from the binary, verifies byte identity and runs [a separate replay](Results/deployment.csv) of the exported `evolvedContact` function against 1,024 CPU scalar predictions per model. Maximum normalized difference for the small export was 1.49 × 10⁻⁸.

An earlier [60-case pilot](Preliminary/heldout.csv) used a direct shear output and an absolute stiffness prediction. Its small model gave 0.33338 mN shear MAE. [First](Preliminary/run1.csv) and [repeat](Preliminary/run2.csv) whole-scene timings differed markedly. Those data concern the superseded pilot. We expanded the [original corpus](Preliminary/manifest.csv) and changed both the contact readout and the training targets. Most test cases were also inspected during that pilot. Test data were never used as training examples or selection fitness, but a new blind packing and new materials are needed for an independent research result. The fixed-GRU ablation in the teacher report found no average gain from adding teacher supervision. A controlled comparison with repeated EXAMM seeds is still needed.

## Reproduce

Use Windows x64, LLVM-MinGW with mingw32-make, CMake, Node.js 18+ and a D3D11 hardware device. Use the pinned EXACT checkout under `Research/exact`. The frozen teacher predictions and data are included. Run from the project root with fresh search and audit destinations.

```powershell
./Approaches/07-EXAMM-4/Evolution/Build.ps1 -Compiler clang++.exe -CMake cmake.exe
node ./Approaches/07-EXAMM-4/Evolution/Run.cjs ./Checks/FitnessBuild/Student.exe ./Checks/EXAMM4-Search 560 720
./Checks/FitnessBuild/StudentAudit.exe ./Approaches/07-EXAMM-4 ./Checks/EXAMM4-Search/Winners ./Checks/EXAMM4-Audit
```

To replay the shipped winners directly, pass `./Approaches/07-EXAMM-4/Evolution/Winners` as the second argument to StudentAudit.exe. The audit verifies the exported code and keeps generated files under the output directory. Hardware timing, concurrent work and training order can affect selection. Re-running a search leaves the installed simulation unchanged.
