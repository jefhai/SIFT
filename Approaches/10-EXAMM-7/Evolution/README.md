# EXAMM - 7 · Direct recurrent pair impulses

[Shader](Pair.hlsl) · [C++20 header](Pair.h) · [Winner](winner.json) · [Search](Search.cpp) · [Input preparation](Samples.py) · [Audit](Audit.py) · [Held-out results](Results/heldout.csv)

**One shared network predicts normal and tangential impulses directly.** Seed 7741, candidate 74, was selected by validation loss. It uses 52 active parameters and one persistent float. The two additional coefficients in the friction readout were fitted separately. The selected delta-RNN cell receives the material damping feature and its previous activation. With material properties held constant this cell tracks contact age. Current geometry and kinematics also feed the output layers. The state does not retain a full contact trajectory.

## Test results

The evaluation covers all 2,258 intervals in 888 pair episodes from 33 held-out [simulations](../../08-EXAMM-5/Data/manifest.csv). The analytical control uses a fixed normal restitution and overlap response with slip cancellation and Coulomb friction. Error is mean length of the three-component impulse residual, in nanonewton seconds. We compare against the original high-resolution DEM labels, including their second tangent component. The projected training targets are scored separately.

| Condition | All rows | 136 impact rows | Other 2,122 rows |
|---|---:|---:|---:|
| Analytical control | 1,246.69 | 767.37 | 1,277.41 |
| Direct network, seed 7101 | 1,179.57 | 453.81 | 1,226.09 |
| Direct network, seed 7741 | 1,177.25 | 450.40 | 1,223.83 |
| Direct network, seed 8101 | 1,186.75 | 541.76 | 1,228.08 |
| Selected network, packed half state | 1,177.25 | 450.40 | 1,223.83 |
| Selected network, forced fresh state | 1,175.61 | 446.63 | 1,222.33 |
| Projected labels themselves | 1,129.10 | 80.56 | 1,196.30 |

The selected network reduced combined error **5.57%** against the analytical control across the complete test set. The larger **41.30%** reduction applies to NormalImpact, SpinningImpact and FastSpin only. Normal impulse error decreased from 1,207.89 to 1,132.90 nN·s across all rows. Tangential error rose slightly from 254.45 to 254.56 nN·s. The scalar opposing-slip direction cannot reproduce tangential spring release in an independent perpendicular direction.

Against the [archived EXAMM - 5 results](../../08-EXAMM-5/Evolution/Results/cases.csv) with packed state, average error fell **3.67%**, from 1,222.15 to 1,177.25 nN·s. [Matched results](Results/comparison.csv) show 27 of 33 cases improved. This comparison reuses the prior recorded results with the same case names, row counts and impulse metric. The models use different features and decoders. It cannot isolate the contribution of a particular architectural change.

Resetting state every interval slightly improved the test score. This test provides no evidence of a recurrence advantage. The theoretical work limit also omits impulse supply from simultaneous neighbouring contacts. Loaded and strongly driven episodes therefore retain substantial error even for the projected labels. The row audit uses prescribed initial states and contact histories. Whole-scene trajectories, actual GPU cost, contact detection and comparisons to TRACE belong to separate evaluations.

## Interface and units

```hlsl
float3 pairImpulse(float dt, float ra, float rb, float mred, float depth,
                   float approach, float slip, float kn, float kt, float zn,
                   float zt, float mu, bool reuse, inout float2 hidden)
```

Use SI quantities. Depth is signed overlap at the start of the interval, approach is positive closing speed, slip includes both grain spins, and reduced mass is in kilograms. Spring stiffnesses are in N/m. Damping ratios and nominal friction are dimensionless. The function sorts radii internally. The caller identifies an active contact, initializes history to zero on birth, sets reuse only for that same pair and expires history on release. The result contains normal impulse divided by reduced mass, nonnegative tangential impulse magnitude divided by reduced mass and the effective friction coefficient. Apply shear opposite the contact slip and update both bodies with equal and opposite impulses. The caller handles all neighbourhood weighting, integration, external forces and boundaries.

For positive overlap `d`, signed approach `u`, nonnegative slip `s` and step `dt`, use the local speed unit `V = max(1e-8, hypot(u,d/dt))`. Set `d=0` for a gap. Both network output channels are direct dimensionless impulse coordinates. A zero output gives a zero impulse.

```text
cap = max(0, u + sqrt(u² + kn d² / mred))
N = min(cap, 2 V max(0, x))
T = min(mu_eff N, (2/3.5) s max(0, y))
```

The factor 3.5 comes from contact slip including spin for two solid spheres. In an isolated pair the relative kinetic work divided by reduced mass is `−u N − s T + (N² + 3.5 T²)/2`. The normal limit permits at most the initial stored spring energy. The tangential range ensures nonpositive tangential work. This bound applies to a single response. Repeated use of the same stored energy or simultaneous impulses requires a separate check by the integrator.

[Replay.cpp](Replay.cpp) checks the portable C++20 export with both radius orders and with packed history. [Checks](Results/checks.csv) show exact radius-swap symmetry. Maximum absolute deviation from binary inference for either impulse per mass was 2.79e−7 m/s for both float and half-stored history. The largest floating-point excess over the isolated work allowance was 1.21e−14 J. The audit accepts 2e−6 times the initial available energy plus 1e−18 J for single precision. It independently regenerates the shader from every frozen binary and checks the exact SHA-256. This CPU audit makes no GPU call.

## Training

[Samples.py](Samples.py) reads the indexed EXAMM - 5 episodes by their original simulation split. Within each training case we retain up to 12 episodes, balancing singletons and persistent contacts. Validation retains up to 16 episodes per case. Each selected sequence contributes at most 16 consecutive steps, giving 2,660 training and 1,366 validation rows. [Episode indices](Winners/sequences.csv) and [input hashes](Results/inputs.csv) preserve provenance. A small CSV supplies inherited EXACT input labels. Actual optimization receives the chronological sequences in train.txt and valid.txt.

Input slots are sorted radii divided by 0.0016, reduced mass divided by 0.000013, signed depth divided by `dt V` clipped to [−2,1], `u/V`, `s/hypot(s,V)`, `kn/300`, `kt/300 + zt`, `zn/0.25`, `480 dt` and `mu`. Training projects the DEM normal impulse onto the available normal range and its opposing-slip component onto the tangential range. The work limit, Coulomb bound and velocity scales match the exported decoder. Mean error against these projected targets was 0.01473 m/s versus 0.03235 m/s for the control.

The effective friction readout fits least squares to `hypot(Jt, Js)/Jn` on 402 training slides with slip above 0.015 m/s, normal impulse per reduced mass above 0.0001 m/s and slip greater than twice the latter speed. The result is `clamp(0.905731645287 mu + 0.0196156895572, 0.01, 1)`. On 197 held-out slides, RMSE improved from 0.1081 for nominal friction to 0.1009. Absolute error worsened from 0.0383 to 0.0572. This input-to-effective-friction calibration is a separate statistical fit. It neither infers material identity nor changes the intrinsic material coefficient.

[Train.py](Train.py) uses the pinned [EXACT implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) and [existing Windows fitness build](../../03-EXAMM/ContactLab/fitness/Build.ps1). Three independent single-worker searches evolved 92 proposals each. Each used two islands of six, two mutations, one-step edge delays, eight stochastic backpropagation iterations and simple, UGRNN, MGU, GRU and delta node choices. Each candidate must replay the checkpoint validation MSE within 1e−7. Deployment eligibility requires one or two persistent values, at most 64 active parameters and representable delay inputs. Delayed timestep edges are excluded because timesteps can change.

[Direct.h](Direct.h) evaluates the validation response. Loss sums mean absolute normal and shear errors per mass, 0.25 times isolated work error per mass, 0.10 times each absolute and positive integrated normal displacement error divided by step length, and 0.15 times normal error below 0.015 m/s approach and slip. Displacement error resets after eight intervals. Cost penalties are 0.00002 per state word, 0.000001 per active parameter and 0.000005 per nonlinear operation. These proxies favor small models. This run did not use hardware timings in the search. The selection score governs EXAMM insertion and final ranking. Every proposal appears in the winning seed folders under [Winners](Winners).

## Reproduction

Run from the Sift root with Python 3.12, NumPy 2.3.5, x64 LLVM-MinGW clang++, CMake, mingw32-make and the pinned checkout in Research/exact. Use new output directories. The first two commands audit the saved binaries. The last two train and audit a fresh set without overwriting the deployment.

```powershell
./Approaches/10-EXAMM-7/Evolution/Build.ps1 -Compiler clang++.exe
python -B ./Approaches/10-EXAMM-7/Evolution/Audit.py ./Checks/PairBuild/Pair.exe clang++.exe ./Checks/PairAudit
python -B ./Approaches/10-EXAMM-7/Evolution/Train.py ./Checks/PairBuild/Pair.exe ./Checks/PairSearch
python -B ./Approaches/10-EXAMM-7/Evolution/Audit.py ./Checks/PairBuild/Pair.exe clang++.exe ./Checks/FreshPairAudit ./Checks/PairSearch/Winners
```
