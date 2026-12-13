# Collision objectives for model selection

`Impacts.h` measures what a model does when each prediction changes the next input. Its three losses are dimensionless and lower is better. The model receives no reference trajectory or analytical spring history. See the [prescribed histories](../reference/) for the force convention and the [original free-impact audit](../rollout/README.md) for the conservation checks.

## Usage

The standalone C++17 header needs a mutable model with `reset()` and `step(const double*)`. The latter returns an object with normalized `fn` and `ft`. Give each worker its own model. Each call resets the model at the start of each impact and leaves its final state intact. Reset it before using it elsewhere.

| Split | Purpose | Cases | Material seed | Motion seed |
|---|---|---:|---:|---:|
| 0 | Fixed validation during selection | 12 | 492817 | 619387 |
| 1 | Fresh held-out comparison after selection | 128 | 815021 | 903817 |
| 2 | Reproduce the previous free-impact suite | 128 | 127317 | 372891 |

Use only `fit::evaluate(model, 0)` for evolution or ranking. A worker generates the analytical outcomes for each split on first use and caches them separately. No random generator is shared between calls. The comparison splits use 64 independent parameter draws and their lateral and spin mirrors. Count these as 64 material combinations per split. Validation uses 12 independent draws with alternating lateral signs. Each seed increments once per independent draw. The seven radius classes come from geometric midpoints of the same sieve bins used in the reference. The new suites draw fresh continuous coefficients and initial velocities, while reusing familiar size classes and distribution bounds.

## Physical experiment

Two initially touching spheres start with zero total linear momentum. The lighter and heavier contact regimes each account for half of a split. The incoming normal speed is `q sqrt(kn / mred)` with q sampled in 6–18 or 24–44 µm. This is the nominal undamped peak compression for a radial collision. The incoming lateral speed magnitude is 0.025–0.34 m/s. Spin speeds at each surface are drawn independently in ±0.105 m/s. The model may encounter deeper compression than the prescribed histories cover.

After one free drift the solver advances in 2 µs semi-implicit Euler steps, updating the normal, tangent and surface velocities on each overlap. Equal and opposite impulses act at the overlap midpoint. Both spins receive the torque from the same contact point. Each sphere has inertia 0.4 m r². There are no external forces. A run ends at first separation or 4 ms.

The analytical reference uses a unilateral linear spring with viscous damping and a tangential spring with displacement history. Its scalar displacement follows the rotating tangent. The tangential trial force is projected onto the Coulomb interval, with the stored shear displacement corrected on sliding and erased at zero normal load. The learned model predicts both components from the same eleven scaled features used in the reference data. Its inputs remain unclipped. Multiply both outputs by 0.032 N, project the normal force to nonnegative values, then clamp the tangent to ±µ Fn. This projection alone permits energy gains.

## Losses

For each successful impact take R as the ratio of outgoing kinetic energy to initial kinetic energy, including spin. The subscript ref denotes the analytical endpoint for this initial state. Compare the two trajectories at their own separation times. Let p denote peak overlap, T contact duration including the first drift, and U initial relative centre speed. All three denominators are positive for every case.

* **Energy** measures the absolute error in dissipated energy fraction plus an additional penalty for net energy creation. Use `abs(R − Rref) + 4 max(0, R − 1)`.
* **Penetration** measures relative peak overlap error in either direction. Use `abs(p − pref) / pref`.
* **Stability** combines outgoing state and duration errors. Compute dV as the two-sphere mean Euclidean error in centre velocity and dW as the mean of each radius times its absolute spin error. Use `(dV + dW) / U + 0.25 abs(T / Tref − 1)`.

Cap each successful loss at 4. A failure contributes 5 to every loss, including errors that cannot be measured at a valid endpoint. Average each loss over **all** trials. A failure means a timeout, nonfinite output or state, kinetic energy above 100 times initial at any step, or separation between centres no larger than the larger radius. The latter two are computational cutoffs for unstable candidates. The weights, caps and cutoffs are scoring choices. They have no status as material constants.

The diagnostics `velocityError` (m/s), `spinError` (rad/s, unweighted by radius), `gains` (R > 1.000001) and `worstRatio` cover separated cases only. They read zero when no case separates, so inspect `failures` first. `peakUm` covers all finite overlaps observed before stopping, including failed trajectories. Inspect these raw quantities alongside the losses because caps can conceal the magnitude of an excursion.

## Frozen baseline checks

The two archived models were tested after fixing the scoring rules and seeds. Results below use the projected predictions for both force components.

| Split | EXAMM | Energy | Penetration | Stability | Failures | Gains | Largest R |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 955 | 0.50486 | 0.94410 | 0.97908 | 1 | 0 | 0.92231 |
| 0 | 965 | 0.41828 | 0.13519 | 0.35623 | 0 | 3 | 1.39551 |
| 1 | 955 | 0.72131 | 0.89736 | 0.98860 | 15 | 5 | 1.05790 |
| 1 | 965 | 0.32715 | 0.12909 | 0.32125 | 0 | 27 | 1.89756 |
| 2 | 955 | 0.37313 | 0.63659 | 0.70641 | 7 | 1 | 1.01149 |
| 2 | 965 | 0.22971 | 0.16336 | 0.28945 | 0 | 16 | 1.46432 |

Run the standalone regression test from this folder with LLVM-MinGW on the path. Use ordinary IEEE floating-point settings so nonfinite checks remain active.

```powershell
clang++.exe -std=c++17 -O3 -Wall -Wextra -static TestPhysics.cpp -o TestPhysics.exe
./TestPhysics.exe
```

The reference scored zero on all three suites. The previous audit's separation, gain, overlap, velocity and spin diagnostics agreed for both frozen models on split 2. Independent threads returned identical losses for 965. A model returning NaN, one returning 10¹⁰⁰ and one returning zero force each failed all 12 validation cases and scored 5 for every component.

The small validation suite is susceptible to overfitting. Model 965, for example, separates every pair but can increase kinetic energy substantially. A good mean score alone cannot certify dissipative contacts. This experiment covers short, isolated planar impacts with synthetic material coefficients. It does not establish stability under sustained loading, 3D multibody interaction or the larger simulation timestep.
