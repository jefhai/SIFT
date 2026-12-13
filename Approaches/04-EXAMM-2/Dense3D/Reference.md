# Three-dimensional contact reference

[Reference.cpp](Reference.cpp) runs a small, fully mobile grain bed on the CPU. It compares a linear spring and dashpot discrete element model (DEM) with the frozen [genome 947](../../03-EXAMM/ContactLab/resting/results/slope-5167/Model.h) and bounded shear. Both advance at **2 µs**. The same 80 spheres fall into a box, encounter a moving floor and continue under gravity after it stops. Each seed starts the two laws from exactly the same positions and persistent grain IDs.

**Result.** At 100 ms, all three learned runs retained more kinetic energy than their analytical partners. The moving floor also did more work on each learned bed. At 300 ms, translation slowed substantially in both sets, and spin still exceeded the diagnostic rest threshold in every run. These observations do not establish energy creation by the network.

## Reproduce

From the Sift project root, with LLVM-MinGW on the path, choose fresh results directories.

```powershell
New-Item -ItemType Directory -Force -Path Checks | Out-Null
clang++.exe -std=c++17 -O3 -Wall -Wextra -static Approaches/04-EXAMM-2/Dense3D/Reference.cpp -o Checks/Dense3D.exe
./Checks/Dense3D.exe Checks/Dense100
./Checks/Dense3D.exe Checks/Dense300 300
```

The optional duration is an integer between 100 and 1,000 simulated milliseconds. The default is 100. One invocation produces six rows in `summary.csv` and one observation per millisecond per run in `history.csv`. On the development machine the six 100 ms simulations took about 1.5 s together. The 300 ms repeat took about 10.6 s. These single-thread CPU times include diagnostic work. All 600 common history rows matched exactly in those two runs. Changes in compiler arithmetic can cause later trajectories to diverge.

## Physical setup

- **Packing.** Use diameters at the geometric midpoints of the seven [Sift sieve intervals](../../../Documentation/Measurements.md). Counts in ascending diameter order are 18, 16, 16, 14, 9, 5 and 2. This approximates the simulated grain size distribution. At 1,600 kg/m³ particle density the sample weighs 366.42 mg. Each mass is 4πρr³/3 and each isotropic moment of inertia is 0.4mr².
- **Initial state.** MT19937 seeds 1597, 4187 and 9281 drive rejection sampling. Place large grains first, reject overlaps, then shuffle the IDs. The initial region measures 8.20 × 8.55 mm horizontally and 13.2 mm high, with about 24.75% solid volume. The box has four stationary side walls, a floor and an open top. Initial velocities and angular velocities are zero.
- **Drive.** Gravity is 9.80665 m/s² along −Y. From 52 to 68 ms the floor acts as a conveyor moving in the X and Z directions. Its velocity follows one cycle of 1 − cos(2πt/T), scaled to move the surface 1.2 mm in X and 0.7 mm in Z over T = 16 ms. The box boundaries stay fixed. The floor then stops. The initial bed is still settling when shear begins.
- **Integration.** Compute contact forces from the same pre-step state, update linear and angular velocities, then drift positions. Spheres need no orientation variable for the isotropic inertia. No sleeping, artificial global drag, rolling resistance or torsional resistance is applied.

## Contact history and forces

Each unordered grain pair owns a fixed slot indexed by its two sorted IDs. A 0.25 mm skin extends the candidate list beyond geometric contact. Rebuild whenever any centre moves half that distance from its last build position. Retain previously active pairs for separation checks. Reset the private recurrent state and shear vector on separation, even if the same grains touch again. Zero normal load erases the elastic shear vector. Recurrent history can persist while the grains still overlap. Every millisecond an exhaustive pair scan checks contact identity against geometry.

The contact normal **n** points from B to A. Apply equal and opposite forces at the midpoint of the overlap, with both torques computed about the respective centres. Surface velocity includes **ω × arm** for each body. Resolve the relative velocity into normal separation speed vₙ and tangential vector **vₜ**. Wall contacts use the actual wall plane and prescribed surface velocity. Both models use the analytical wall law with the [infinite support mass limit](https://docs.lammps.org/fix_wall_gran.html).

For a continuing contact, rotate the previous shear vector by the shortest rotation between old and new normals. Remove residual normal roundoff. Then rotate about the new normal through the mean particle angular increment projected on the normalized sum of the two normals. A wall contributes zero angular velocity. This transports the stored spring through tilt and common twist. It follows the twirling principle in [Kuhn, Suzuki and Daouadji, page 7](https://arxiv.org/pdf/2002.10231#page=7). The code uses a first-order finite-step update and does not implement that paper's full within-step slip-transition treatment.

The following parameters match the [EXAMM 2 material inputs](../Contacts.hlsl). Normal and shear stiffnesses are 220 and 121 N/m, damping ratios 0.15 and 0.065, and friction coefficient 0.56. With reduced mass m, normal compression δ and normal stiffness k, the common force law is

    Fn = max(0, k δ − 0.30 √(k m) vn)
    ξtrial = transported ξ + Δt vt
    Ft_trial = −121 ξtrial − c vt

**Analytical.** Use k = 220 and c = 0.13√(121m). Project the trial shear onto the disc of radius 0.56 Fn. On sliding, recover ξ = −(Ft + c vt)/121. This is a vector extension of the [reference history law](../../03-EXAMM/ContactLab/reference/README.md) and [linear tangential spring model](https://docs.lammps.org/granular_tangential_models.html).

**Genome 947.** Evaluate the frozen double-precision export once per overlapping pair per step. Slip enters as a magnitude, compression input is capped at 44 µm, and input speeds are limited to 1 m/s. The force calculation still uses the actual overlap and velocity. Set k = 205 + 180 y₁ N/m. Choose c so the trial shear along the slip direction approaches the second output scaled by 0.032 N. Clamp c to 0.5–1.5 times the analytical damping coefficient, using nominal damping at or below 10⁻⁷ m/s slip. The full two-dimensional spring remains in the tangent plane. The same friction projection and sliding correction apply. The network's hidden values are scalars.

Startup checks cover shortest rotation, common twist, an oblique pair's net force and net torque, and reproduction of the first force after separation and re-entry. The test aborts on invalid states, catastrophic overlaps or inconsistent pair counts.

## Observations

Each cell below gives the analytical value followed by the learned value. Energy includes translation and rotation. The tail uses the last 10 ms of each run.

| Seed | Floor work, µJ | Kinetic energy at 100 ms, µJ | Tail speed at 100 ms, mm/s | Tail speed at 300 ms, mm/s | Tail spin at 300 ms, rad/s |
|---|---:|---:|---:|---:|---:|
| 1597 | 1.866 / 2.527 | 0.02053 / 0.06177 | 13.45 / 16.66 | 1.360 / 0.463 | 3.20 / 2.68 |
| 4187 | 2.769 / 3.010 | 0.04860 / 0.09093 | 17.98 / 19.28 | 0.507 / 0.564 | 10.52 / 1.72 |
| 9281 | 1.888 / 3.269 | 0.04462 / 0.06200 | 17.62 / 21.92 | 0.648 / 0.787 | 1.70 / 5.47 |

| Seed | Distinct pairs by 100 ms | Recontacts by 100 ms | Maximum overlap, % of summed radii | Mean overlap in final 10 ms of 300 ms, µm | Active pairs at 300 ms |
|---|---:|---:|---:|---:|---:|
| 1597 | 246 / 263 | 2,729 / 2,538 | 1.465 / 1.369 | 0.443 / 0.360 | 124 / 127 |
| 4187 | 245 / 243 | 2,451 / 2,571 | 1.425 / 1.616 | 0.598 / 0.497 | 121 / 129 |
| 9281 | 250 / 268 | 2,523 / 2,822 | 1.534 / 1.305 | 0.519 / 0.386 | 135 / 126 |

The rule for `quiet` requires RMS centre speed below 1 mm/s **and** RMS angular speed below 1 rad/s, both averaged over the final window. Neither model met both conditions on any seed at either duration. A nearly static contact graph can conceal spin. For seed 4187 the analytical bed had zero pair changes over the last 10 ms at 300 ms while retaining a spin RMS of 10.52 rad/s.

## Reading the files

- `initial_potential_uJ` sums mgy relative to the floor. `floor_work_uJ` integrates force on grains dotted with belt velocity. `peak_ke_uJ`, `release_ke_uJ` at 68 ms, `final_ke_uJ` and `tail_ke_uJ` include both kinetic terms. `final_spin_uJ` is the rotational part alone. Variable stiffness, gravity, friction and stored spring energy preclude a passivity conclusion from kinetic energy alone.
- `tail_rms_mm_s` and `tail_spin_rad_s` average squared magnitudes over grains and steps before taking the square root. `mean_height_mm` is the unweighted centre mean. `top_mm` is the highest grain surface.
- `pair_evals` counts one update per overlapping unordered pair. `sliding_evals` counts Coulomb projections under positive load. Wall contacts are separate. `first_pairs + recontacts − losses` equals the active pair count. Every reopening counts, even after a gap of one step. `tail_changes` adds births and separations in the last 10 ms.
- Maximum overlap in micrometres and maximum percentage of summed radii are independent maxima over grain pairs. `tail_overlap_um` averages overlap over all pair evaluations in the final window. `tail_pairs` is the mean simultaneous count. History rows sample contact geometry at the start of the final 2 µs step of each millisecond, with energy and height after that step. Contact event counts and work are cumulative. Other history columns are instantaneous.

This is a small, wall-dominated numerical reference. The three paired realizations do not validate real litter or establish a statistical advantage. The test isolates the local force law at the training timestep. It cannot verify large-step GPU accuracy, scoop mechanics, contact cache capacity or full-bed throughput.
