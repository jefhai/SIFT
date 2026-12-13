# Does each layer carry the weight above it?

This held-out experiment follows coupled vertical chains during a change in load. Every moving grain feels gravity and the contact forces of its current neighbours. In static equilibrium, adding all equations of motion above a given contact cancels the internal forces. That contact must then support the total weight above it plus the externally applied top load.

## Run

Include `Columns.h` in a C++17 or later program. Use a single CSV stream and write the header once. Model names should contain no commas or line breaks.

```cpp
rest::columnHeader(csv);
rest::columns("analytic", fit::impact_detail::Teacher{}, csv);
rest::columns("candidate", model, csv);
```

The template copies the supplied prototype for each pair. The copy must support `reset()` and `step(const double*)` returning a normalized `.fn`. Each uninterrupted contact has its own memory, reset on first overlap or recontact. No model is trained here. The analytical control uses the same integration code and the unilateral linear spring and damper from [the collision benchmark](../fitness/Physics.md).

## Physical setup

Three columns contain one clamped bottom grain and four, five or six moving grains. The following sieve indices run from bottom to top, including the fixture grain.

| Column | Grain indices | Moving grains |
|---|---|---:|
| 0 | 2, 5, 3, 0, 4 | 4 |
| 1 | 6, 2, 0, 4, 5, 1 | 5 |
| 2 | 1, 4, 6, 2, 0, 3, 5 | 6 |

Sift's seven sieve bins have diameter edges 1, 1.19, 1.41, 1.68, 2, 2.36, 2.8 and 3.35 mm. Each grain has the geometric midpoint diameter of its bin. Mass is 1600 kg/m³ times sphere volume. The fixed grain's mass contributes no weight to the moving stack. The pair law keeps both material masses in the reduced-mass feature and damping coefficient even at the bottom. The fixture absorbs the bottom reaction and fixes the centre of that grain.

Each column uses a fresh MT19937 sequence seeded by 761993 + column index. Draw material parameters from the same ranges as the [isolated contact test](../fitness/Physics.md) in top-to-bottom order. Each contact has its own normal stiffness and damping. Gravity is 9.80665 m/s².

The solver measures downward displacement relative to a chain of just-touching spheres. For each pair, signed overlap d equals upper displacement minus lower displacement. Its derivative v is the approach speed. Positive d activates the contact. Analytical support is max(0, kn d + cn v). Learned support is max(0, 0.032 fn) N with the same eleven inputs as the contact benchmark, including zero tangential speed. The solver applies equal and opposite forces to neighbouring moving grains, accumulates every force from the same state, then updates speeds and positions by semi-implicit Euler at 2 µs. The load directions and contact order are fixed by the vertical guide.

## Load cycle

Each independent column starts at rest with the analytical gravity preload. For contact i, write Mᵢ for the sum of masses of **all** moving grains above it, including the grain touching it. For applied top load L, the expected support and compression are

```text
Fᵢ = Mᵢ g + L
dᵢ = Fᵢ / knᵢ
```

These are the evaluation targets. Only the initial positions use them. No forces or positions are corrected toward these targets during simulation. The same state evolves through three consecutive 40 ms phases.

1. **gravity** holds the original weight to check whether the model preserves a known equilibrium.
2. **loaded** ramps an additional downward force onto the top grain over 20 ms and holds it for 20 ms. The added force equals the weight of all moving grains. This doubles the bottom support and adds the same force to every layer.
3. **unloaded** removes that force over 20 ms and holds for a final 20 ms to check recovery.

The ramp uses 10t³ − 15t⁴ + 6t⁵ with t from 0 to 1. A preliminary cosine ramp left the tallest analytical column moving at up to 0.155 mm/s RMS at the end of unloading. Zero slope and curvature at both ends of the final ramp reduced this residual without relaxing the velocity threshold.

## Read the CSV

Each model produces 45 rows, one per column, layer and phase. They share trajectories. The experiment has three independent columns. Layer 0 is the bottom contact. `upper_mass_mg` is the immediately supported grain's mass. `above_mass_mg` is the cumulative mass Mᵢ. `top_uN` records the final load in that phase. `target_uN` and `target_um` give the expected force and overlap. Across this suite the target forces span 17.86–1102.07 µN and the target compressions span 0.126–5.434 µm.

The final 4,000 pre-step samples (8 ms) determine each row's settling statistics. `tail_mean_uN` measures average support. `tail_mean_um` is mean signed compression, so a gap gives a negative value. Both relative errors are RMS deviations from the corresponding positive target divided by that target. `tail_speed_rms_m_s` measures the upper grain's absolute motion in the guide. A row earns `settled=1` only if the contact stays closed throughout the tail, each relative RMS error is at most 10%, and RMS speed is at most 0.1 mm/s. These are diagnostic thresholds. A whole stack passes a phase only when every layer passes.

`openings` counts transitions out of contact in the phase. `tail_open_fraction` is the fraction of tail samples with a gap or just touching. A nonfinite state or normal force, speed exceeding 2 m/s, overlap reaching the smaller grain's radius or a gap larger than 5 mm stops that column. These cutoffs limit unstable trajectories. `steps` counts completed updates in that phase, normally 20,000. All rows of an interrupted phase and all subsequent rows for that column have `failed=1`, empty tail fields and `settled=0`. Later phases have zero steps.

## Frozen checks

The analytical law settled all 45 layer-phase rows. Its maximum relative RMS errors were 0.277% for force and 0.277% for compression, rounded upward. The greatest tail RMS speed was 0.0231 mm/s. A separate implementation of the same law through the model interface also settled all 45 rows. Repeating the evaluation produced identical CSV hashes. Independently summing the recorded grain masses reproduced the target support and compression for every row.

For example, column 2 has 56.190 mg of moving grains. At the bottom, analytical mean support progressed from 551.04 to 1102.24 to 550.79 µN. At the top it progressed from 139.55 to 690.66 to 139.45 µN. The different baseline forces reflect the mass carried by each layer.

Archived EXAMM 955 stopped early in all three columns under gravity. EXAMM 965 completed the three cycles but settled zero of 45 rows. The controls show why a completed trajectory and accurate average support alone cannot demonstrate rest.

This test isolates normal support under a frictionless vertical constraint. It excludes lateral rearrangement, shear, spin and force redistribution through a three-dimensional bed. The soft contact coefficients are synthetic, and 120 ms of evolution cannot establish long-term creep or stability at the runtime timestep.
