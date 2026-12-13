# Two-grain contact reference

Can one model learn a different tangential force for two contacts with identical instantaneous inputs? At step 32 of [test01](data/test01.csv) and [test02](data/test02.csv), **all 11 observed inputs match**. The normal force is 3.806 mN in both cases. Earlier motion left different elastic shear displacements, so the tangential forces are −2.427 and +2.427 mN.

This is a **controlled synthetic contact test**. An external driver prescribes local kinematics for two soft spheres. The solver evaluates the force law at each step. It does not integrate a free collision or run the full GPU bed. The contact orientation stays fixed and there is one scalar tangent. The [TRACE paper](https://arxiv.org/html/2609.02991v2) motivates keeping history on a contact edge. This small test isolates that idea without a graph network, neighbour aggregation or rollout training.

## Data and scoring

[Reference.cpp](Reference.cpp) generates one 64-step positive-compression contact per CSV. Step duration is 2 µs, giving a 128 µs observation window. Each contact begins preloaded with zero elastic tangential displacement. Its compression rises, levels off and partially unloads. Prescribed slip changes direction at least twice. Each odd file is paired with the following even file. They share the same radius, material and compression schedule, with mirrored tangent motion. Each pair belongs to one split. The split-specific seeds and SHA-256 digests appear in [verification.json](verification.json).

| Files | Contacts | Frames | Sticking | Sliding | Mean absolute tangential force difference at step 32 |
|---|---:|---:|---:|---:|---:|
| train01–train36 | 36 | 2,304 | 1,976 | 328 | 1.454 mN |
| valid01–valid08 | 8 | 512 | 380 | 132 | 2.739 mN |
| test01–test08 | 8 | 512 | 462 | 50 | 2.196 mN |

Use columns 1 through 11 to predict columns 12 and 13 at the **same step**. Keep a separate hidden state for each active pair. Start fresh for each file. Supply no file number, seed, prior target force or teacher displacement. All fields have fixed scales. Multiply each CSV value by the following scale to recover physical values.

| Columns in order | Scale | Interpretation |
|---|---:|---|
| ra, rb | 0.0016 m each | Sphere radii |
| mred | 0.000013 kg | Reduced mass |
| compression | 0.000020 m | Positive normal overlap δ |
| vn | 1 m/s | Compression rate, positive on approach |
| vt | 1 m/s | Signed relative surface slip speed, including both spins |
| kn, kt | 300 N/m each | Normal and tangential spring stiffness |
| zn, zt | 0.25 each | Damping ratios |
| mu | 1 | Coulomb coefficient |
| fn, ft | 0.032 N each | Normal magnitude and signed tangential force on A |

Report each force component's MAE in mN by multiplying normalized errors by 32. Also check the seven stationary rows at zero-based steps 29–35. A memoryless model must issue the same prediction for both members of a pair there. By the triangle inequality, its minimum mean absolute error over the matched **test window** is half the mean true separation, **1.098 mN** for Ft. That bound does not apply to the whole sequence. Test for non-negative normal forces and friction violations before and after any constraint projection.

## Physical reference

The seven [Sift size classes](../../../../Documentation/Measurements.md) use diameter √(lower × upper) for each sieve interval. The sample design balances radius coverage instead of reproducing the bed's frequency distribution. Each sphere has mass 1,600 × 4πr³/3 kg with r in metres. The reduced mass is mA × mB / (mA + mB). These are ideal spheres of a dry bentonite-like material. No laboratory contact measurements enter this test.

The implementation is a one-dimensional specialization of the spring and dashpot contact family described by the [LAMMPS granular models](https://docs.lammps.org/pair_granular.html) and [tangential history equations](https://docs.lammps.org/granular_tangential_models.html). The parameters are deliberately soft numerical choices. Normal stiffness ranges from 115 to 295 N/m. Tangential stiffness is 42–78% of normal stiffness. The normal and tangential damping ratios span 0.065–0.19 and 0.018–0.075, respectively. Friction ranges from 0.31 to 0.72.

The normal points from A to B along +X, the tangent lies along +Y and both spins are measured about +Z. The driver specifies relative centre slip and both angular velocities. It combines them at the overlap midpoint into the one observable slip velocity. With ξ as the private tangential spring displacement and Δt in seconds, the update is

    vn = (δ − δ_previous) / Δt
    vt = (vA − vB)·t + ωA (ra − δ/2) + ωB (rb − δ/2)
    cn = 2 zn √(kn mred)
    ct = 2 zt √(kt mred)
    Fn = max(0, kn δ + cn vn)
    ξ_trial = ξ + vt Δt
    Ft_trial = −kt ξ_trial − ct vt
    Ft = clamp(Ft_trial, −mu Fn, +mu Fn)

When sticking, retain ξ_trial. When sliding, set ξ = −(Ft + ct vt) / kt to avoid accumulating deformation beyond the cap. On separation or loss of normal load, clear ξ and return zero force. The force on A is −Fn n + Ft t and B receives its negative. Sphere spin enters the surface velocity only. A full solver would need torque integration, a rotating tangent frame and contact creation and deletion. The reference uses translational reduced mass for both damping terms as a modelling choice.

The maximum sampled Δt √(kn / mred) is 0.034881. This resolves the reference spring timescale with a small increment. The 480 Hz simulation step would be over 1,000 times longer. The test gives no stability guarantee at that step or evidence of a speedup over the analytic update.

## Reproduce and verify

From this folder, write a fresh comparison dataset to a separate directory.

```powershell
clang++.exe -std=c++17 -O3 -Wall -static Reference.cpp -o Reference.exe
./Reference.exe repeat
```

The generator checks the friction cap, non-tensile normal force, elastic return after sliding, separation reset, finite scaled values, history reversals and mirrored responses. It requires the two motion regimes in every split. An independent replay using only the rounded CSV inputs reproduced the 3,328 force pairs to within 2.32 × 10⁻¹⁶ N. All 182 paired stationary rows matched exactly on the eleven inputs and differed in tangential force.
