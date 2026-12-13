# Dynamic settling of a small grain bed

[Bed.h](Bed.h) drops **28 grains in four layers** under gravity. Each grain can translate horizontally and vertically and spin about the axis normal to the plane. Several neighbors can push on one grain at once. New contacts, sliding, rebound and repeated encounters all occur without a prescribed motion. The evaluation lasts 80 ms. Only the last 10 ms enter the late measurements.

The geometry and material constants are fixed independently of model scores. The fixture uses no training traces, validation labels or search outputs. A model supplies only the grain-to-grain force law. Gravity, integration and the analytical tray are identical across runs.

## Initial conditions

The open tray is 14.6 mm wide. Each layer contains one sphere from each of the seven [sieve classes](../../../../Documentation/Measurements.md), with diameter equal to the geometric mean of its sieve bounds. The particles retain three-dimensional solid-sphere mass and inertia even though their centres move in a plane. Density is 1,600 kg/m³, gravity 9.80665 m/s² and the combined weight is 2,275.57 µN.

The fixed order from left to right, bottom layer first, is

```text
4 1 5 2 6 0 3
2 6 3 0 1 4 5
5 0 2 4 3 6 1
1 3 6 5 0 2 4
```

Class 0 is the smallest. Each row splits its spare width into eight spacings. The first left margin alternates between 1.3 and 0.7 spacings. Each grain is placed vertically above the already placed grains at its horizontal coordinate, then raised an extra 90–184 µm according to its index. All 28 start at rest and release at once. The smallest initial surface gap is 78.8 µm and the initial top reaches 10.134 mm.

## Integration and force history

The test uses 40,000 simultaneous steps of 2 µs. Every step first accumulates forces and torques at a shared pre-step state. It then advances linear and angular speeds before updating positions. There is no sleeping, velocity cutoff or additional drag. Checking all 378 unordered pairs is practical at this scale.

Each grain pair has a permanent slot keyed by the two original indices. A slot holds one copy of the candidate's recurrent state, or the scalar tangential spring displacement for the analytical control. New geometric overlap resets the slot, including on every return after separation. Contacts use the same [input scales](../reference/README.md) and damping convention as the training reference. Stiffnesses are 220 N/m normal and 121 N/m tangential. Normal and tangential damping ratios are 0.15 and 0.05. Friction is 0.50.

For the smaller-index grain A and its neighbor B, the normal points from A to B. The tangent is the normal rotated 90° counterclockwise. Signed slip includes both surface spins. The lever arms are the two radii minus half the overlap, so the equal and opposite forces act at one common point. With velocity difference `vA − vB`, positive normal speed means approach. If overlap is δ, the analytical control uses

```text
Fn = max(0, kn δ + cn vn)
ξ_trial = ξ + vt Δt
Ft = clamp(−kt ξ_trial − ct vt, −μ Fn, μ Fn)
```

Each damping constant is twice the corresponding damping ratio times the square root of stiffness times reduced mass. The scalar shear history follows the rotating tangent. Sliding corrects the spring displacement to the capped force, and zero normal load clears it. Candidate outputs are converted from normalized force to newtons. Negative normal force is suppressed and tangential force is limited to the same Coulomb interval. The integration applies `−Fn n + Ft t` to A and its negative to B. Each grain's torque is the signed tangential force times its own lever arm.

The rough floor uses the analytical spring and dashpot with one separate tangential memory per grain and the actual centre-to-floor lever arm. The vertical walls use normal contact only. Fixed boundaries use the whole moving mass in the damping constant. This arrangement allows a direct comparison of vertical floor reaction and weight, without side friction carrying some of the weight. Vertical side planes guide the particles until the entire sphere clears the 16 mm upper exit plane. Each exit is counted once and removes that grain. The original weight remains the reporting denominator.

## Reading one CSV row

Call `rest::bedHeader(csv)` once, then `rest::bed(name, prototype, csv)` for each model. Use a comma-free name. Passing `fit::impact_detail::Teacher{}` selects the analytical law. Output names include units where applicable.

| Columns | Meaning |
|---|---|
| `status`, `steps`, `grains`, `escapes` | Completion state, completed steps, initial grain count and exits. An `ok` status means the run completed. Check the separate exit count. |
| `early_ke_nJ`, `late_ke_nJ` | Mean total translational plus rotational kinetic energy over 0–10 ms and 70–80 ms, respectively. Escaped grains no longer contribute. |
| `early_speed_rms_m_s`, `late_speed_rms_m_s`, `late_spin_rim_rms_m_s` | RMS centre speed and late RMS rotational rim speed over active grain samples. |
| `weight_uN`, `late_floor_uN`, `late_floor_weight_ratio`, `late_floor_rmse_rel` | Original weight, mean late reaction, ratio of those two forces, and RMS instantaneous reaction error divided by the original weight. |
| `peak_overlap_um`, `peak_overlap_radius_ratio`, `late_overlap_radius_ratio` | Largest absolute overlap and largest fraction of the smaller participating radius, over all contacts including fixtures. The final field uses only the late window. |
| `starts`, `recontacts`, `peak_rebound_m_s`, `late_pairs` | Counts of grain-pair contacts beginning and returning, maximum normal separation speed on opening, and mean late number of simultaneous overlapping pairs. |
| `vertical_balance_error_Ns` | Maximum absolute mismatch between the accumulated net vertical external impulse and the sum of current and exited-grain vertical momenta. |

A nonfinite prediction or state, overlap reaching a particle radius, or loss of every grain ends the run. Missing windows have empty CSV fields. A low final kinetic energy after substantial losses is ambiguous. Read motion together with exits, overlap and support force. No single score or settling threshold is imposed.

## Analytical control and sensitivity

The control completed all 40,000 steps with zero escapes. Mean kinetic energy fell from **253.17 to 6.11 nJ**. RMS centre speed fell from **46.62 to 7.91 mm/s**, and late rotational rim speed was 9.22 mm/s. Mean floor reaction reached 102.02% of the initial weight, with an instantaneous relative RMS error of 8.02%. The bed was still moving at 80 ms.

There were 481 grain-pair contact starts, including 436 returns. The maximum normal separation speed was 84.63 mm/s and the late mean pair count was 28.13. Peak overlap reached 1.81% of a particle radius. The vertical momentum residual stayed below 1.87 × 10⁻¹⁸ N·s. A second run gave the same printed row. An independent analytical implementation through the normalized candidate interface also verified one reset per start.

For the analytical law only, `rest::bed_detail::run(fit::impact_detail::Teacher{}, factor)` divides the timestep and multiplies the sample counts by the given factor. Across these four runs the initial geometry and duration were unchanged, and every grain remained in the bed.

| Step | Largest overlap | Late floor / weight | Late RMS speed | Late kinetic energy |
|---:|---:|---:|---:|---:|
| 2 µs | 18.551 µm | 1.0202 | 7.91 mm/s | 6.112 nJ |
| 1 µs | 18.550 µm | 1.0349 | 14.47 mm/s | 12.755 nJ |
| 0.5 µs | 18.555 µm | 1.0084 | 6.60 mm/s | 2.879 nJ |
| 0.25 µs | 18.557 µm | 1.0044 | 1.91 mm/s | 0.284 nJ |

Peak compression and average support were similar across refinements. Late motion varied substantially as the sequence of impacts changed. Small differences in residual kinetic energy do not establish a better constitutive law. The short run, planar geometry and one initial configuration limit generalization. This fixture cannot establish a static equilibrium, a three-dimensional angle of repose, or performance at full litter-box scale.
