# Free oblique collisions with spin

**The analytical normal force with the fixed GRU tangential force gave the smallest outgoing velocity and spin errors among the learned methods.** All 128 collisions separated with this combination, and none gained kinetic energy. The projected EXAMM 955 model failed to separate seven pairs within 4 ms. The depth-limited EXAMM 965 model separated every pair but added energy to 16 collisions. These results show why a force prediction benchmark alone cannot establish reliable dynamics.

## Results

Each learned method uses the same held-out impacts. “Both” predicts normal and tangential forces. “Tangent” uses the analytical normal force with the model's tangential output. Every applied force obeys the non-tension and Coulomb bounds. The last row also applies the sliding guard below.

| Method | Separated | Gains at separation | Worst final / initial kinetic energy | Peak overlap (µm) | Velocity error (m/s) | Spin MAE (rad/s) | Duration MAE (µs) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Analytical reference | 128 | 0 | 0.9452 | 36.13 | 0 | 0 | 0 |
| EXAMM 955, both | 121 | 1 | 1.0115 | 142.83 | 0.03525 | 60.16 | 323.32 |
| EXAMM 965, both | 128 | 16 | 1.4643 | 38.98 | 0.03120 | 69.88 | 25.95 |
| Fixed GRU, both | 128 | 0 | 0.9785 | 40.26 | 0.01687 | 35.19 | 48.56 |
| EXAMM 955, tangent | 128 | 9 | 1.2184 | 36.15 | 0.01770 | 52.76 | 0.81 |
| EXAMM 965, tangent | 128 | 1 | 1.0060 | 36.13 | 0.02070 | 66.38 | 0.69 |
| Fixed GRU, tangent | 128 | 0 | 0.9441 | 36.13 | 0.01037 | 31.11 | 0.53 |
| EXAMM 965, tangent with sliding guard | 128 | 0 | 0.9402 | 36.13 | 0.01574 | 48.32 | 0.66 |

Velocity error is the mean Euclidean difference between predicted and reference centre velocities, averaging both spheres equally. Spin and duration use mean absolute errors. Each comparison uses that method's own separation time. The energy ratio includes translation and rotation. A gain means the ratio exceeds 1.000001. Endpoint statistics exclude timed-out trials. Peak overlap, maximum momentum errors and correction counts include every trial. In [impacts.csv](impacts.csv), the velocities and energy ratio of a timeout refer to the final simulated instant while still overlapping.

[Summary by speed band](summary.csv) · [All 1,024 simulations](impacts.csv) · [Source and output hashes](hashes.json)

All seven timeouts occurred in the higher-speed band. In impact 120, EXAMM 955 reached 142.83 µm overlap. The largest gain for EXAMM 965 occurred at lower speed in impact 35, where the outgoing kinetic energy exceeded the incoming value by 46.43%. Across all methods and steps, absolute linear momentum drift remained below 5.60 × 10⁻²¹ kg·m/s and absolute angular momentum drift below 3.62 × 10⁻²² kg·m²/s. Conserving momentum did not prevent these energy gains.

## Protocol

- [Collide.cpp](Collide.cpp) uses 64 new material and initial-condition configurations. Each is repeated with mirrored lateral velocity and spin. The 128 simulations per method are paired, with 64 independent parameter draws. No combination of normal stiffness, tangential stiffness and friction occurred in the [prescribed contact data](../reference/README.md). The material seed is 127317 + floor(id/2) and the impact seed is 372891 + floor(id/2).
- The spheres start just touching, with zero centre-of-mass velocity. Normal approach speed spans 0.0343–0.6391 m/s. The lower and higher bands use an undamped radial overlap estimate of 6–18 and 24–44 µm, respectively. The approach speed equals that estimate times √(kn/mred). Actual overlap depends on damping, rotation, lateral motion and the force model. The higher band deliberately probes beyond the 20 µm input scale. Inputs are not clipped.
- The lateral centre speed magnitude is sampled between 0.025 and 0.34 m/s. Each initial signed surface spin speed is sampled between −0.105 and +0.105 m/s. The moments of inertia use the solid-sphere formula 0.4mr². There is no gravity, imposed motion or external work.
- After the first free drift, each step recomputes the normal from A to B and rotates the tangent accordingly. The scalar reference spring rotates with this local basis. Network state starts at zero and persists for the entire overlap. The [955](../evolution/Model.h), [965](../short/Model.h) and [fixed GRU](../gru/Inference.h) networks use the same 11 scaled inputs as in the reference experiment. Each simulation feeds back its own positions, velocities and spins. The normal-force substitution changes only the applied force. The network follows its original internal recurrence.
- At overlap δ, use lever arms a = ra − δ/2 and b = rb − δ/2 so both forces act at one point. The impulse on A equals Δt (−Fn n + Ft t), and B receives its negative. The spin increments are a Ft Δt / IA and b Ft Δt / IB. Semi-implicit Euler advances velocities and spin before positions. Each step is 2 µs. Stop at the first non-overlap or after 2,000 steps (4 ms). The reference separated in 164–808 µs.
- For learned outputs, enforce Fn ≥ 0 and |Ft| ≤ μFn. In the two CSVs, `negative_before_clamp` counts negative normal candidates after any normal substitution and `ft_clamps` counts Coulomb interventions. The analytical reference applies its own bounds inside its force function. Its zero intervention counters indicate no extra projection stage.

## Sliding-only guard

The extra control intentionally suppresses elastic shear recoil. For relative surface slip vt, let D = 1/mred + a²/IA + b²/IB. The tangential impulse J changes slip by DJ at the current contact orientation. Project the Coulomb-limited impulse into the interval between 0 and −vt/D. This stops the impulse from increasing or reversing slip, and the corresponding kinetic change J vt + DJ²/2 is non-positive.

The guard changed 8,699 of 22,108 tangential impulses (39.3%) for the EXAMM 965 tangent model. It removed the one measured gain and reduced both spin and velocity errors. It also prevents the spring from returning stored energy at zero slip. This is a deliberately dissipative diagnostic control. It was added after viewing the initial results, so a fresh holdout would be needed to confirm the improvement.

## Reproduce

From this folder on Windows with LLVM-MinGW clang++ on the path, use PowerShell.

```powershell
clang++.exe -std=c++17 -O3 -Wall -Wextra -static Collide.cpp -o Collide.exe
./Collide.exe ../gru/weights.txt repeat
```

A second run of the same executable produced identical CSV hashes. The benchmark tests one planar contact at a time using synthetic soft-sphere parameters. The analytical model is a numerical reference. This test cannot certify a physical bentonite sample, crowded 3D interactions, real-time throughput or stability at Sift's much larger simulation timestep.
