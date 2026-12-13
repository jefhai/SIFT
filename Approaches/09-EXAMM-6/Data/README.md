# EXAMM - 6 direct contact references

[Cases](manifest.csv) · [DEM generator](Generate.cpp) · [Independent checks](Verify.cjs) · [Refinement](convergence.csv) · [Separate Sand calibration](Calibration/README.md)

This experiment predicts the impulse a prescribed moving solid delivers directly to a grain in one coarse interval. The generator uses generic finite flat plates with solid surfaces or openings cut through their full thickness. It uses neither the SIFT scoop mesh nor its dimensions. Identical local features describe flat faces, moving edges and rounded rims. Shape, motion, simulation ID and future contact status are excluded from the feature vector.

## Splits and geometry

The 96 folders have the form `index-geometry-motion-split`. For example, [013-Slot-Lift-train](013-Slot-Lift-train) contains a single rounded slot with a lifting trajectory. Every simulation is assigned to exactly one split. Seeds, material parameters, dimensions and motion coefficients are recorded in the manifest.

| Split | Cases | Sequences | Candidate intervals | Positive normal impulse | Near opening and positive impulse |
|---|---:|---:|---:|---:|---:|
| Training | 48 | 274 | 3,698 | 1,547 | 283 |
| Validation | 18 | 85 | 1,255 | 611 | 46 |
| Test | 30 | 180 | 2,142 | 852 | 228 |
| All | 96 | 539 | 7,095 | 3,010 | 557 |

- Training covers a solid plate, a single rounded slot, twin slots, a circular bore, four bores and three channels. Its eight motion profiles include lifts, nearly horizontal pushes, ramps, turns, oscillatory pulses, crosswise sweeps, steady support and slow pitching.
- Validation reserves three motion profiles on those six layouts. They tilt, sweep with lateral oscillation or brake beneath already loaded columns.
- Testing reserves **every** run with mixed slots and holes or diagonal slots and **every** chirped motion with changing angular rate. These geometry and trajectory families are absent from fitting and validation. Other motions reappear with the reserved geometries. Some local contact states on the solid parts of these plates can closely resemble training states. Only a subset of observations involve the apertures.

The seed is 83673 + 17563 × zero-based layout ID + 33199 × zero-based motion ID. The interval divisor cycles among 1, 2 and 4 by layout and motion. Variants within the same motion family therefore have different timing and independent initial conditions. Inclination and heading determine the initial world-space basis. Translation and rotation follow analytic trajectories with velocities evaluated at every microstep. The plate exerts forces on the grains and its prescribed trajectory supplies work.

Each opening is a disk or the sweep of a disk along a finite straight segment. The planar material domain is a rectangle with these disjoint regions removed. Combining the planar signed distance and the through-thickness distance gives a 3D distance and normal, including the curved approach to a rim. There is no invisible surface covering an opening. The short fixtures include 36 distinct grains observed fully below the underside with their horizontal projection fitting within an aperture. This diagnostic samples interval endpoints and does not measure an accurate sifting rate. Each sphere receives one nearest-point response from the plate at a time. A wide sphere spanning two opposite rims may therefore alternate supports.

The simulations include groups of three widely spaced grains, dense ten-grain patches and four preloaded three-grain columns. A supported column is initialized by summing the weight above each contact and dividing by its normal stiffness to obtain compression. Grains are dry spheres of density 1,600 kg/m³. Their radii sample six size classes. They translate and spin under gravity, contacts, friction and rolling resistance.

## Inputs and outputs

| File in each folder | Purpose |
|---|---|
| [input.csv](013-Slot-Lift-train/input.csv) | Initial state for each grain, including radius, mass, inertia, position, velocity and spin |
| [openings.csv](013-Slot-Lift-train/openings.csv) | Local center, axis, segment half-length and radius for each through-cut. A solid plate has just the heading row |
| [trajectory.csv](013-Slot-Lift-train/trajectory.csv) | Boundary pose by interval, translation and angular velocities, plus its three local basis vectors in world space |
| [contacts.csv](013-Slot-Lift-train/contacts.csv) | Time-ordered candidate sequences, pre-interval features and integrated moving-solid labels |
| [impulses.csv](013-Slot-Lift-train/impulses.csv) | All grains in every interval, including far grains, with separate direct and grain-neighbour contributions |
| [states.csv](013-Slot-Lift-train/states.csv) | State after each coarse interval |
| [audit.csv](013-Slot-Lift-train/audit.csv) | Kinetic energy, contact work, numerical increments and counts of contacts, separations and recontacts |

### Contact feature contract

All dimensional columns use SI units. `episode,step` are zero-based within a folder and its sequence, respectively. `frame` indexes the state **before** the interval. State 0 is in the input file.

| Fields | Measurement at the beginning of an interval |
|---|---|
| dt, r, mass | Interval duration, radius and mass |
| gap, ny | Signed center distance to plate material minus radius, and world y component of the outward normal. Compression gives a negative gap |
| approach, slip | Closing speed relative to the instantaneous moving surface and tangential surface speed including grain spin |
| angular | Magnitude of the rigid solid's angular velocity in rad/s |
| clearance | Full nearby opening width if its boundary controls the planar distance within two radii, including positions above a cut. Else 0.020 m |
| packing | Number of other centers closer than 1.15 times the sum of the two radii |
| pressure | Sum over neighbours of positive overlaps divided by the corresponding summed radii. This is a dimensionless compression proxy |
| mu | Plate friction coefficient |

A candidate satisfies gap ≤ max(1.25r, max(0, approach) Δt + 0.35r). This rule uses only the starting geometry and motion. All 3,010 reference intervals with positive direct impulse passed the rule. Many candidates have zero target. A sequence follows one grain across consecutive candidates and ends upon leaving the band. The fine solver clears spring memory at separation. The training sequence may contain a gap and subsequent recontact. In the full simulation, geometric contact detection and feature identity can reset the learned state sooner.

The two scalar target columns are `jn`, the sum of nonnegative normal force × microstep, and `jt`, the magnitude of the accumulated **vector** tangential impulse. Both are measured in N·s. They include only the direct moving-solid contact. The Coulomb bound jt ≤ μ jn holds even as the contact frame rotates. Additional fields expose normal and tangent world impulses (`jnx…jnz`, `jtx…jtz`), angular impulse at the grain center (`lx…lz`), work and contact events. In the complete impulse ledger, `px…pz` and `tx…tz` give the net linear and angular impulses from other grains. Neither these diagnostics nor the final states are predictors.

## Integration and checks

Double-precision semi-implicit Euler resolves intervals of 1/480, 1/960 and 1/1920 s with 1,042, 521 and 261 equal microsteps respectively. The largest observed fine-step parameter h √(kn/mred) was 0.04022. Normal and tangential stiffnesses are 220 and 121 N/m, with damping ratios 0.15 and 0.065. Grain friction is 0.56, plate friction varies between 0.25 and 0.71, and rolling resistance is 0.016. Normal force is nonnegative. The tangential spring follows the contact plane and is returned to the sliding limit when the projected force reaches the Coulomb disk. A rolling couple resists relative rolling, capped at the one-step stopping impulse.

At each fine tick, direct power from the plate includes force dotted with velocity of the material point and rolling torque dotted with plate angular velocity. Internal power includes relative motion of contacting surfaces. The kinetic balance includes the exact quadratic increment of the discrete velocity update. The ledger also reports gravity work from actual displacement. A small accounting residual checks algebraic consistency. It does not establish that energy dissipation matches laboratory material.

[The verifier](Verify.cjs) reconstructs pre-step geometry, wall speed, slip, packing and pressure from the exported states. It checks the friction limit, split policy, episode continuity and momentum changes for every grain. There were 347 recontacts. The worst closure error was 3.76 × 10⁻¹⁶ N·s for linear impulse and 1.27 × 10⁻¹⁹ N·m·s for angular impulse. The largest internal kinetic accounting residual was 1.06 × 10⁻¹⁹ J.

For [288 convergence checks](convergence.csv), the initial state and spring history were cloned on the first, middle and last intervals. Doubling the microsteps gave an aggregate relative L2 difference of **0.05006%** across the normal and tangential impulse vectors. The largest one-interval position difference was 1.035 µm. These comparisons test local numerical resolution. The fixtures are intentionally small, with simplified solid geometry and synthetic material parameters. A full-bed free rollout, physical calibration and direct measurements of throughput remain separate tasks.

## Reproduce

Run from this directory using C++17 with LLVM-MinGW and Node.js 18+. The generator is CPU-only and requires a fresh output directory.

```powershell
node Verify.cjs
New-Item -ItemType Directory -Force ../../../Checks | Out-Null
clang++.exe -std=c++17 -O3 -ffp-contract=off -static Generate.cpp -o ../../../Checks/Generate6.exe
../../../Checks/Generate6.exe ../../../Checks/Replay6
node Verify.cjs ../../../Checks/Replay6
```

An independent repeat yielded the same ordered CSV digest `dfd996355dc18791e4e8c542443769e86a3078d435d01f2506cf3333ec987e92`. The [Sand calibration script](Calibration/README.md) is a separate training-prefix check for the benchmark and does not contribute rows to this corpus.
