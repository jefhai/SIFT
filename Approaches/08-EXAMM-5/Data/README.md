# EXAMM - 5 impulse references

[Case index](manifest.csv) · [Double-precision C++ generator](Generate.cpp) · [CSV verifier](Verify.cjs) · [Time-step comparison](convergence.csv)

**The target is the impulse accumulated during a simulation step.** Each numbered folder contains one independent small 3D DEM simulation. A coarse step lasts 1/480, 1/960 or 1/1920 second. Each grain has a position, linear velocity, angular velocity, material density, radius, mass and solid-sphere inertia. Every grain in a fixture participates in contact resolution. The spheres and their material parameters are synthetic. These fixtures approximate local regions of the litter and moving scoop. They do not come from cropping a frame of the full simulation.

## How much of the scoop reaches training?

The tool affects the simulated trajectories. The shared contact model never sees a scoop mesh, tool pose, wall distance, surface normal, slat spacing or tool speed as an explicit input. [Samples.py](../Evolution/Samples.py) reads grain pairs from impulses.csv. [Generate.cpp](Generate.cpp) writes grain-to-solid reactions separately in walls.csv. The solver resolves the [scoop geometry](../../Scoop.hlsl) analytically. A separate forecast for the HUD sees pose and slat information. It does not set grain forces.

The [selected training sequences](../Evolution/Winners/sequences.csv) contain 503 histories spanning 2,057 pair intervals after sampling. The [coverage audit](../Check/GeometryCoverage.cjs) joins those pairs to wall contacts by case, interval and grain ID, verifying summed contact ticks against the manifest. Reproduce it with `node ./Approaches/08-EXAMM-5/Check/GeometryCoverage.cjs` from the project root.

| Training geometry | Selected intervals | Either grain touched the moving tool | Either received a positive normal impulse from it |
|---|---:|---:|---:|
| Three cylindrical slats | 75 | 31 | 28 |
| Inclined rail | 111 | 44 | 44 |
| Rail and back corner | 82 | 35 | 34 |
| All three | 268 | 110 | 106 |

[Raw counts](../Results/geometry-coverage.csv) show that 13.0% of training intervals came from these fixtures. In 5.35% of the complete selection at least one grain touched a moving tool surface. The contacts need not occur simultaneously within that interval. This count excludes the oscillating floor and static container. Pressure can also propagate indirectly to a pair away from the tool.

### Comparison with TRACE

[Zhou et al., sections 2.6–2.7 and Table 1](https://arxiv.org/html/2609.02991v2) train on particle positions from 2D and 3D material point method simulations of collapsing sand inside a rigid container. The examples include floor, wall and sand-body collisions. They infer interaction forces from motion. They first fit acceleration with reference states, then feed predictions back during rollout training. The paper also describes explicit wall projection. Its reported training benchmarks do not include a moving scoop.

The paper describes position features. The [released 3D code](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/trace/tracegnn/model3d.py#L359-L383) supports clipped distances to all six faces. Our [checkpoint verification](../../05-TRACE/Reference/Verify.py) checks that this option is on in the released Sand-3D model. The [compact TRACE scene](../../05-TRACE/Training/README.md) was fitted separately to small DEM pours with a moving floor. Its inputs use particle position. The scoop is a runtime constraint.

A useful next test is to extract moving-tool patches from actual scoop strokes. Hold out complete geometries, slat counts and stroke paths. Compare existing grain-only inputs with local surface distance, normal, relative tool velocity and clearance to a second surface. Keep solid projection analytical. Measure the residual learned effect on grain interactions, work by the scoop, severe overlap, retained mass, discharge and dig time.

## How to find an input

For example, [085-SlatEdge-train-1-d1](085-SlatEdge-train-1-d1) is case 085, the first training variant of SlatEdge, using the full simulation interval. The `d2` and `d4` suffixes indicate half and quarter intervals. Each folder name encodes the index, fixture, split, one-based variant and interval divisor. The manifest also supplies its generator seed and physical parameters. Always keep the complete simulation in one split.

| Cases | Fixture | Purpose |
|---|---|---|
| 001–012 | NormalImpact | Twelve independently spaced head-on pairs moving under gravity |
| 013–024 | SpinningImpact | Oblique impacts with both grains rotating up to 225 rad/s per axis initially |
| 025–036 | FastSpin | Faster impacts, initial approach speed 0.55–1.22 m/s and spin up to 490 rad/s per axis |
| 037–048 | LoadedRest | Six grains precompressed to support their own weight and a sustained top load |
| 049–060 | LoadRelease | Same equilibrium construction with the top load released after four intervals |
| 061–072 | DensePocket | Eleven spheres under elevated body load in a confined patch |
| 073–084 | NeighbourChange | A tangentially oscillating floor beneath a mixed-size packing |
| 085–096 | SlatEdge | Three moving cylindrical slats with a catch plate |
| 097–108 | SlopingRail | A translating inclined plane on one side of the bed |
| 109–120 | ScoopCorner | Intersecting moving rail and transverse back plane |
| 121–132 | FreeSurface | An initially settled surface with a displaced and spinning top grain |

Each family has four variants per interval. The first two are training examples. The third is reserved for validation and the fourth for testing. The seed is 92131 + 14387 × family index + 6353 × variant index + 281 × divisor, with zero-based indices. Each duration has an independent realization. The paired refinement checks below use the **same** state at two numerical resolutions.

| Split | Folders | Sequences | Pair intervals |
|---|---:|---:|---:|
| Train | 66 | 1,801 | 4,410 |
| Validation | 33 | 960 | 2,249 |
| Test | 33 | 888 | 2,258 |
| Total | 132 | 3,649 | 8,917 |

There are 5,268 continuation rows, 2,828 pair recontacts across the simulations, and 6,636 records with transverse impulse magnitude above 10⁻¹³ N·s. All families appear in every split. The test evaluates fresh initial conditions, parameters and motions within known families.

## Files and units

All physical quantities use SI units. The table describes the generated CSVs in each simulation.

| File | Contents |
|---|---|
| [input.csv](085-SlatEdge-train-1-d1/input.csv) | Grain state at frame 0, after any settling, at 17 significant digits |
| [states.csv](085-SlatEdge-train-1-d1/states.csv) | Grain state after each coarse interval, including every surrounding particle |
| [springs.csv](085-SlatEdge-train-1-d1/springs.csv) | Persistent contacts, original birth time in seconds, last normal and full tangential spring vector at every frame boundary |
| [events.csv](085-SlatEdge-train-1-d1/events.csv) | Contact starts and separations at the resolution of the fine solver, including events wholly inside one simulation step |
| [impulses.csv](085-SlatEdge-train-1-d1/impulses.csv) | Pair inputs and integrated impulses, grouped by contact sequence and then step |
| [walls.csv](085-SlatEdge-train-1-d1/walls.csv) | Linear and angular impulses exerted on each grain by an individual boundary, normal impulse, work and active ticks |
| [trajectory.csv](085-SlatEdge-train-1-d1/trajectory.csv) | End time and tool displacement, kinetic and elastic energies, work, rolling loss, numerical residual and contact counts |

Indices `i` and `j` are zero-based. In a patch with N grains, N through N+4 represent the floor, left side, right side or sloping rail, front and back. N+5 through N+7 identify the cylindrical slats. A contact already active at frame 0 can have a negative birth time during the approximately 48 ms preparation. Impacts have no boundaries. The column starts in static force equilibrium. Dense, boundary and surface fixtures use 11 dynamic grains with walls representing the confined surroundings. Slat and rail trajectories are analytical test shapes. Their geometry and motion are defined in `Patch::geometry` and `Patch::tool`.

### Inputs at the beginning of an interval

- `frame` maps the interval to the transition from state f to f+1. `pair` identifies a consecutive history within the folder. `step` starts at zero. Identification uses both grain IDs. A gap or a recorded separation prevents carrying a prior recurrent state into the next episode.
- `dt,ra,rb,mred` describe the interval, radii and reduced mass. `depth` is the signed sum of radii minus center distance. Negative values describe a gap. `approach` is positive when closing. `slip` is the speed of the relative tangential velocity at the surface, including spin.
- `kn,kt,zn,zt,mu` give stiffnesses in N/m, damping ratios and the Coulomb coefficient. The dimensionless rolling resistance `roll` is in the manifest. `wix…wiz,wjx…wjz` are the two initial spin vectors in rad/s.
- `nx…nz` points from j toward i. `tx…tz` is the unit direction of initial slip. At zero slip a deterministic orthogonal direction is chosen. The transverse axis is n × t. `xi1,xi2` are the starting tangential spring projections in meters, transported to the interval's starting frame.

### Labels and contact events

The generator exports overlapping pairs, pairs whose starting normal velocity predicts a crossing, and pairs that actually contacted during the interval. This includes 152 predicted crossings with no active tick. The actual contact criterion preserves unexpected births for reference analysis. It uses future information for **row inclusion**. A deployment broad phase must discover its own candidates. Contact activity, final states and labels must never become predictors.

During each fine tick the frame follows the changing normal by shortest-arc rotation and then twists with the mean normal spin. The scalar `jn` is the integral of nonnegative normal force, and `jt,js` integrate signed shear along the two transported axes. The labels `jx…jz` independently integrate world-space force on grain i. Force on j is its opposite. Since axes rotate, a single fixed-basis reconstruction of the three transported components need not equal the world-space vector. `lix…liz,ljx…ljz` are angular impulses in N·m·s at each center, including rolling couples. `peak` is maximum positive penetration during the interval. `births,ends,active_ticks,connected` diagnose continuity. When separation and recontact occur in the same interval the output sums both events and the subsequent recurrent history resets.

## Reference solver

The solver uses double-precision semi-implicit Euler with 1,042, 521 or 261 uniform substeps per coarse interval, respectively. Each step ends at exactly the prescribed interval duration. At full resolution the nominal fine step is 1.99936 µs. For the quarter interval rounding up to 261 maintains a step no larger than this. The largest observed h √(kn/mred) was 0.049964. The dry-sphere model uses gravity 9.80665 m/s², mass 4πρr³/3 and inertia 0.4mr². The radius bins follow the [project's dry fill](../../../Documentation/Measurements.md).

Normal force is max(0, kn δ − 2 ζn √(kn mred) vn), where vn is positive for separation. Project the tangential spring plus dashpot force onto the Coulomb disk and return the spring to its sliding limit. Clear it at zero force or separation. Rolling couples oppose relative rotation tangential to the contact and leave pure twist alone. The resisting magnitude is limited by both μr Fn Reff and the angular impulse required to stop just that relative roll in one fine step. Equal and opposite couples act on a pair.

`wall_work` integrates boundary force dotted with prescribed boundary velocity. `body_work` uses actual displacement times the body force at each fine step, including the top load when present. The `dissipated` column is initial minus final kinetic and stored spring energy plus these two external work terms. It includes integration error. The separate kinetic identity uses pre-update power and the exact quadratic velocity increment of the semi-implicit update.

```text
energy_error = K_after − K_before − body_power_dt − wall_work
               − internal_work − integrator_increment
```

A small residual verifies accounting. It does not show that a time-discrete dry contact law conserves mechanical energy.

## Verification and reproducibility

At the first, middle and last intervals of every case, the starting grain and spring states were cloned for an independent run with twice as many substeps. Across [396 matched intervals](convergence.csv), the L2 norm of the difference in world-space pair impulses divided by the L2 norm of the finer impulses was **0.03545%**. The largest position difference was 2.104 µm. Peak velocity and angular velocity differences were 0.00534 m/s and 9.61 rad/s. These are single-interval refinement results. They do not bound accumulated trajectory error.

The [independent verifier](Verify.cjs) reconstructs per-grain linear and angular momentum changes from initial and final states, pair impulses, wall impulses and applied loads. Maximum closure errors after CSV rounding were 1.181 × 10⁻¹⁵ N·s and 1.050 × 10⁻¹⁸ N·m·s. The largest kinetic-accounting residual was 1.931 × 10⁻¹⁹ J. Loaded-rest speed remained below 1.025 × 10⁻¹³ m/s. The verifier also checks split counts, continuous ordering, material and geometry inputs, unit tangents, the Coulomb bound and the persistence of active tools.

Run these commands in this directory using LLVM-MinGW C++17 and Node.js. The generator requires a fresh destination. It is CPU-only and single threaded.

```powershell
node Verify.cjs
New-Item -ItemType Directory -Force ../../../Checks | Out-Null
clang++.exe -std=c++17 -O3 -ffp-contract=off -static Generate.cpp -o ../../../Checks/Generate5.exe
../../../Checks/Generate5.exe ../../../Checks/Replay5
node Verify.cjs ../../../Checks/Replay5
```

On this build the verifier's ordered raw CSV SHA-256 digest is `38c991a51baacb7fbc1ac984137e11218dc5758580f0fd4b69850ea8e3662972`. The data are intended for comparing numerical models. They have no physical calibration against a particular litter bag or scoop. The fixtures cover short bursts of contact motion and loaded equilibrium. Full-bed compression, long-duration stability and runtime performance require separate tests.
