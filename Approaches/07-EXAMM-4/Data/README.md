# EXAMM - 4 contact training data

[Manifest](manifest.csv) · [CPU generator](Generate.cpp) · [Independent CSV checks](Verify.cjs) · [3D contact reference](../../04-EXAMM-2/Dense3D/Reference.cpp)

This corpus contains 68 small, synthetic, double-precision DEM trajectories with a 2 µs integration step. Each family uses four separately seeded simulations. The first two are for training, the third for validation and the fourth for testing. Keep complete folders together when splitting. The seed is `410771 + 1879 × family_index + 23741 × variant`, with zero-based indices in generator order. The generator uses no trained model or external assets.

| Split | Cases | Exported episodes | Contact rows |
|---|---:|---:|---:|
| Train | 34 | 728 | 46,592 |
| Validation | 17 | 358 | 22,912 |
| Test | 17 | 358 | 22,912 |
| Total | 68 | 1,444 | 92,416 |

## Reproduce

Run from this directory in PowerShell with LLVM-MinGW C++17 and Node.js. Use a fresh destination. The generator refuses to replace an existing manifest.

```powershell
clang++.exe -std=c++17 -O3 -static -ffp-contract=off Generate.cpp -o Generate.exe
.\Generate.exe .\repeat
node Verify.cjs .\repeat
node Verify.cjs
clang++.exe -std=c++17 -O3 -static -ffp-contract=off VerifyPhysics.cpp -o VerifyPhysics.exe
.\VerifyPhysics.exe
```

The verifier prints a SHA-256 digest of relative filenames and LF-normalized CSV contents in a fixed order. This run produced `f448855716cd9dcf3789cdef7cd2a54a4a85e1ee702a1b8ad8672ad442522385`. Different math libraries can perturb contact timing and subsequent trajectories. No executable is required to read the included results.

## Experiments

| Folders | Family | Forcing and geometry |
|---|---|---|
| 001–004 | DenseLoad | 24 grains settle under a uniform body acceleration of 1.7–4 times gravity. This increases confinement with a small particle count. |
| 005–008 | LongRest | A vertical 12-sphere column carries 3–9 extra top-grain weights for one second, 500,000 steps. Exact axial alignment excludes lateral disturbances. |
| 009–012 | LoadCycle | Same column with extra load proportional to sin²(2πt/0.092), maximum set by the manifest. |
| 013–016 | Unload | Extra load removed abruptly at 82 ms. |
| 017–020 | RollingSlope | The tray frame sees a gravity vector tilted toward +x by 0.16–0.49 rad. Grains begin with angular and linear velocity. |
| 021–024 | Tumbling | Spinning grains with a translating floor driven in two horizontal directions. |
| 025–028 | MovingSlats | Three 0.60 mm radius parallel rails on 2.4 mm centres translate horizontally and vertically above a catch plate. |
| 029–032 | ToolSweep | An idealized moving blade face pushes a bed from the right and retracts. |
| 033–036 | NeighbourChange | Reversing belt with a smaller transverse component drives repeated rearrangement and recontact. |
| 037–040 | SpinningImpact | 24 spatially separated oblique pairs with independent angular velocities. |
| 041–044 | NormalImpact | 24 isolated normal impacts with zero initial spin. |
| 045–048 | SoftMix | 115–149 N/m normal stiffness, friction 0.31–0.40. |
| 049–052 | StiffMix | 266–295 N/m normal stiffness, friction 0.64–0.72. |
| 053–056 | DropOnBed | A final grain starts an extra 1, 32, 5 or 17 mm above its placement in a settling bed. |
| 057–060 | FreeFall | Seven separated sizes fall from 5, 160, 25 or 80 mm, stopping at 95% of the nominal time to impact. Contact and episode files intentionally contain headers only. |
| 061–064 | MixedDensity | Each pack contains eight grains apiece at 1,240, 1,600 and 1,980 kg/m³. Recomputed mass and rotational inertia feed contact damping and integration. |
| 065–068 | RollingResistance | Inclined tray with a dissipative contact couple. The dimensionless rolling coefficients in order are 0.012, 0.065, 0.026 and 0.041. |

Gravity is 9.80665 m/s² except where multiplied for DenseLoad. The manifest's `load_factor` represents that multiplier or the peak *additional* top-grain weight count for the column families. The default value 1 in other cases applies no extra load. Box dimensions are unused in the free-space families. Moving fixtures follow the analytic functions in `Run::motion` and `Run::walls`. The slat and blade excursion runs from 20 to 72 ms with amplitude scaled by `drive`. Tool and wall interactions affect particle trajectories. Only grain pairs supply training labels.

## Density and rolling controls

The first 60 folders retain all 300 original CSV files byte-for-byte. The eight appended cases also include per-grain `materials.csv` and run-level `physics.csv`. A density change appears in the existing reduced mass feature x2. Rolling resistance affects the motion that generates the data. The two labels still describe force, so the network does not directly predict rolling torque.

In cases 065–068, project the difference in angular velocities into the tangent plane to obtain **ωr**. Apply an opposing torque of magnitude min(μr Fn Reff, |ωr| / (dt (1/IA + 1/IB))) to A and the opposite torque to B. Reff is rA rB / (rA + rB). A wall has zero angular velocity, zero inverse inertia and Reff = rA. Pure twist around the normal is excluded. The second limit prevents the isolated couple from reversing relative roll in one step. The work diagnostic sums τ · ωr dt before integration and excludes other forces. Across these four runs it was −1.036 µJ, with 720,812 rolling grain-pair updates. Mixed packs recorded 308,322 unlike-density pair updates.

[VerifyPhysics.cpp](VerifyPhysics.cpp) repeats each new run with identical initial positions, velocities and contact parameters. It sets all densities to 1,600 kg/m³ in the first comparison and removes the rolling couple in the second. Final per-grain RMS position changes ranged from 1.047 to 1.582 mm for density and 0.676 to 0.813 mm for rolling. Both changes also affected final spin in all eight runs. These paired checks establish sensitivity to each effect. They do not calibrate the coefficients against real litter.

## Within each folder

- `input.csv` and `final.csv` contain persistent zero-based grain ID, radius, mass, moment of inertia, position, linear velocity and angular velocity in SI units. The initial state and manifest parameters specify the experiment together with the generator's drive functions.
- `trajectory.csv` samples bulk diagnostics about 48 times, including spin energy, total kinetic energy, top load, tool displacement and cumulative contact counters. Time is after the reported integration tick.
- `episodes.csv` maps each one-based local pair ID to two grain IDs, contact creation tick, first exported tick and last exported tick. These indices are zero-based and inclusive.
- `contacts.csv` stores 64 consecutive **pre-integration** force evaluations per episode. Steps run from 0 through 63 with no subsampling. Group by folder and pair. A separation clears the full physical spring. Recontact creates a fresh episode.

For each uninterrupted contact with at least 64 ticks the sampler chooses one complete 64-tick block. A deterministic subset retains the first block. The remainder use reservoir sampling over complete blocks with a separate random stream. Cases with more than 24 eligible contacts export at most 24 windows spaced by start-time rank. Of all exported windows, 922 start at birth and 522 begin mid-contact. The physical spring persists before those interior windows, while the learner has no access to that prefix or hidden spring. Shorter-lived collisions are excluded. Training on this sample alone does not demonstrate stable long-duration support.

## Contact model and scaling

The seven representative radii use half the geometric mean of adjacent sieve edges in mm, with edges 1.00, 1.19, 1.41, 1.68, 2.00, 2.36, 2.80 and 3.35. Default density is 1,600 kg/m³ and inertia is 0.4mr². The solver enumerates every unordered pair, transports the vector tangential spring by the shortest arc between successive normals and applies the mean normal twist. Both spheres receive opposite forces at the same contact point. Linear and angular velocities advance before positions. Matching the earlier Dense3D law, the normal points from B to A and relative velocity includes both rotating surfaces.

```text
mred = mA mB / (mA + mB)
Fn = max(0, kn δ − 2 ζn sqrt(kn mred) vn)
Ft_trial = −kt (transported_spring + vt dt) − 2 ζt sqrt(kt mred) vt
```

Project the tangential vector onto the Coulomb disk of radius μ Fn. Sliding returns the spring to the projected force, and zero normal force clears the spring. The scalar shear label is the projection along instantaneous slip, set to zero at slip ≤ 1e−14 m/s. It omits transverse shear, stored static shear at zero slip and the spring's direction. Tangential recoil can make the scalar positive.

| Columns | Values |
|---|---|
| x0, x1, x2 | rA/0.0016, rB/0.0016, mred/0.000013 |
| x3, x4, x5 | min(δ/0.000020, 2.2), clamp(−vn, −1, 1), min(length(vt), 1) |
| x6 to x10 | kn/300, kt/300, ζn/0.25, ζt/0.25, μ |
| fn, ft | Fn / 0.032 N, signed shear / 0.032 N |

## Checks and scope

The generator checks state finiteness, penetration, active tool contact, friction bounds and free-fall kinematics. The largest pair timestep parameter dt √(kn/mred) was 0.04580. The simulations recorded 14,153 recontacts before sampling. The independent CSV verifier checks splits, mass, constant material features within windows, episode chronology, scalar Coulomb bounds and unsaturated normal-force labels. The maximum reconstructed normal error was 3.68 × 10⁻¹² N. On 245 rows compression or approach speed reached the input cap. Targets retain the unscaled physical computation on those rows.

Against continuous ballistic motion the largest final vertical-position error was 1.683 µm, consistent with the finite step. Agreement with the discrete semi-implicit formula was within 1.26 × 10⁻¹³ m across all free-fall steps. These are integration controls. Grain properties and damping are synthetic, particles are dry spheres without cohesion and with rolling resistance confined to the last four cases, and the small fixtures simplify the scoop. Physical calibration and full-bed GPU validation remain separate tasks.
