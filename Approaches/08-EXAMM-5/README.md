# EXAMM - 5 · Impulses over a game step

Open [Sift](../../Play/Sift.exe) and choose **8 · EXAMM - 5**. Press **Tab** to change **Scoop substeps** and **Learned impulses** independently. Use **R** after a change to start from the same bed with fresh history. **Esc** returns to the archive. EXAMM - 2 remains the default.

**Status** — the Windows player and [native DLL](EXAMM5.cpp) have been built. The packaged DLL was loaded, advanced and reloaded with all 1,850,398 grains using Microsoft's Direct3D 11 software implementation (WARP). The desktop GPU benchmark and the Unity player scene cycle are pending. The goal of [30% lower GPU time than TRACE](../../Documentation/EXAMM-5.md) at equal or better physics accuracy remains open.

## The experiment

[Indexed simulations](Data/manifest.csv) · [Reference method](Data/README.md) · [Teacher and controls](Teacher/README.md) · [Evolution and audits](Evolution/README.md) · [Comparison protocol](Check/README.md)

The new target is the impulse accumulated during a complete contact interval, including the two shear components. The [reference generator](Data/Generate.cpp) integrates each full game step at 1/480 s using 1,042 double-precision DEM substeps. Half and quarter intervals use 521 and 261 substeps. The 132 independent case folders include synthetic spinning collisions, static columns, dense pockets, changing neighbours, slats, corners and rail contacts. They are small controlled fixtures. The study still needs new full-bed packings, patches extracted from actual scoop strokes and calibration against physical litter.

The 8,917 pair intervals split into 4,410 training, 2,249 validation and 2,258 testing examples. The [sequence map](Evolution/Winners/sequences.csv) records the subsample used for fitting. A two-layer, 10,722-parameter GRU produced training targets. We trained six independent EXAMM populations with three paired seeds, 96 proposals each. Validation selected [genome 51](Evolution/Winners/Small/winner.json) from the blended-target search with seed 5021. Selection used CPU physics scores and cost proxies. No hardware timing was used to select this release. The training tools include an optional GPU measurement path for a future run on an idle machine.

## Inside the solver

- [Contacts.hlsl](Contacts.hlsl) advances permanent grains on D3D11. Unity supplies the pose, interface and draw buffer. The DLL computes gravity, sphere mass and inertia, rotation, surface slip, the rounded tray and [scoop geometry](../Scoop.hlsl). A separate inherited predictor estimates basket occupancy for the display.
- One [54-parameter recurrent model](Evolution/Winners/Small/Genome.hlsl) serves all contacts. Two UGRNN state values take four bytes per directed pair. Outputs scale analytical normal and tangential impulses within 0.65–1.35 and 0.5–1.5. Contact response includes a normal energy bound, a friction cone, vector spring transport and rolling resistance. Per-contact bounds cannot guarantee global conservation under simultaneous collisions.
- A 16-byte history record stores the permanent neighbour ID, compressed normal, shear spring and recurrent values. Four inline records belong to each grain. Additional contacts use striped spill pages. [Storage.h](Storage.h) defines two nominal banks and one intermediate bank. This reduces the individual record size from 32 bytes in 07. Preallocating inline rows and the extra bank still consumes substantial memory. Physical bandwidth is unmeasured.
- With Auto enabled, the moving scoop triggers two or four steps when its lower edge is near the bed. The first pass compacts a fixed region with a guard band, then indirect dispatches advance only that list before all grains synchronize. Contacts crossing the boundary use a full interval and start new history at synchronization. The split is based on tool sweep, so it can miss compression from fast grain motion alone.
- The scoop resolves before neighbour lookup. A second projection corrects geometry without charging a second tool impulse. A downward load can propagate through a chain of supported grains within the static friction cone. A ground flag travels from the previous solve, with separate floor and sleeping support. This positional approximation addresses a column collapse found in the initial tests. The solver still uses finite-step projection, sleep, damping and velocity limits.

## Measured results

| Test | Analytical control | EXAMM - 5 |
|---|---:|---:|
| Mean vector impulse error on held-out reference intervals | 1,246.46 nN·s | 1,222.15 nN·s |
| Mean trajectory RMSE across 33 CPU fixture rollouts | 0.909 mm | 0.766 mm |
| Rollouts with negative inferred dissipation | 22 of 33 | 20 of 33 |

The selected model cut [impulse error](Evolution/Results/heldout.csv) by 1.95% and reduced [trajectory error](Evolution/Results/rollouts.csv) by 15.7% relative to the analytical control. The latter comparison uses a separate coarse CPU integrator without sleep, adaptive stepping or the player's grounded contact rule. It improved positions on 32 of 33 fixtures. Negative inferred dissipation indicates unresolved energy gain. All predictors also missed 630 intervals with nonzero reference impulse because the analytical response started at zero. The next investigation should model contacts formed during a step, and measure work by the moving scoop and energy gained during projection.

### One full-bed frame on the CPU

[Raw counts](Results/one-frame.csv) · [Compiled assets](Results/payload.csv) · [Driver](SoftwareBed.cpp)

| Solver | Extra steps | p99 overlap | Severe pairs |
|---|---:|---:|---:|
| TRACE Auto | 8 | 69.42 µm | 0 |
| EXAMM - 4 | 0 | 75.84 µm | 58 |
| EXAMM - 5, substeps off | 0 | 110.17 µm | 42 |
| EXAMM - 5, analytical | 8 | 86.99 µm | 5 |
| EXAMM - 5, learned | 8 | 81.19 µm | 5 |

The test starts the 12-slat tool close to the surface, moves it 2 mm down and 2 mm forward over eight nominal steps, then scans all grain pairs. All variants started from byte-identical positions, preserved the particle count and radii and recorded zero cache overflows. Percentiles use overlapping pairs. Severe overlap exceeds half the sum of radii. Subdivision provided the main reduction in severe pairs. TRACE still led on this frame. This is a short regression test, distinct from the 220-frame hardware paths. It cannot measure GPU speed or establish real-world fidelity.

### Kernel checks

[Software tests](Software.cpp) · [Recorded output](Results/software.txt)

The packaged shaders showed zero sideways free-fall acceleration, equal descent of 16 unsupported stacks, no stationary rail creep, and a 58.09 mm drop after half a second on the steep release. None of 144 isolated equal-mass one-step impacts gained kinetic energy in the centre-of-mass frame. The 56 loaded tests used six equal-radius grains per column, 14 radii and 1–4 extra top-grain weights. All passed over 0.5 s, requiring under 5% peak compression and under 0.025 m/s RMS vertical speed in the final 0.1 s. These are new tests of the deployed kernels. They do not imply that the separate CPU rollouts above conserve energy.

## Reproduce

From the project root in PowerShell with LLVM-MinGW on PATH, the first command builds 08 and checks small patches using WARP. The next two commands test the full-size scene DLL and controls in Assets on one CPU thread. The full-size test requires at least 8 GiB of free RAM. Use the player path instead to check an installed build.

```powershell
./Tools/Build-EXAMM5.ps1 -Compiler clang++.exe -Check
New-Item -ItemType Directory -Force ./Checks | Out-Null
clang++.exe -std=c++17 -O2 -static -municode ./Approaches/08-EXAMM-5/SoftwareBed.cpp -ld3d11 -o ./Checks/SoftwareBed.exe
./Checks/SoftwareBed.exe ./Assets/StreamingAssets/Approaches --compare
```

See [development](../../Documentation/Development.md) for the player build. Run the [GPU study](Check/README.md) on an idle GPU. It compares five configurations and three paths with alternating order, profiles separate kernel groups and tests the 30% timing target. The baseline is Sift's compact TRACE implementation. Any claim about the paper's full model requires a separate comparison.
