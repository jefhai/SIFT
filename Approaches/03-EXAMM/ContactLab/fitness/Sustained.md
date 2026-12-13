# Sustained compression after selection

This independent test asks whether two touching grains at rest reach the expected compression when equal, opposite, constant axial loads are switched on. A short free collision ends when the grains separate. Under sustained loading the pair can instead reopen, recontact, oscillate or settle at the wrong compression. The test reads frozen models and provides no feedback to training or selection.

## Reproduce

Compile `Sustained.cpp` with the same flags, headers and libraries as `Audit.cpp` in [Build.ps1](Build.ps1). Run from this folder so `../gru/weights.txt` resolves. Each trial argument names a subdirectory of the results folder containing its own `winner.bin`. For example, given a build folder and a results folder containing the named trials, run

```powershell
& "$build/Sustained.exe" $results physics-1303 force-1303
```

The program creates or replaces `sustained.csv` in the results folder. It includes the analytical control, archived EXAMM candidates 955 and 965, the fixed GRU, then the supplied trials. All runs use the same 48 independent pairs. A repeat run using scratch copies of two pilot genomes produced identical CSV hashes.

## Experiment

For case i from 0 to 47, the sieve indices are `i % 7` and `(3i + floor(i / 7)) % 7`. The radius and mass functions come from [Impacts.h](Impacts.h). Each pair uses its own MT19937 stream seeded by `579211 + i`. The material ranges match the collision benchmark. Draw the target overlap q uniformly from 3 to 14 µm and apply load L = kn q to each grain. The input starts at first touch with no relative motion or stored energy.

The centre of mass stays at rest. In the one allowed axial degree of freedom, x is signed overlap and v is approach speed. A negative x denotes a gap. With reduced mass m the step is

```text
v ← v + (L − Fn) Δt / m
x ← x + v Δt
```

At x ≤ 0 the normal force is zero. At positive overlap the analytical force is max(0, kn x + cn v). Learned predictions use the same eleven inputs as [the impact test](Physics.md), with zero tangential speed. Multiply the normal output by 0.032 N and clamp at zero. There is no tangential or rotational motion, so the tangential prediction does no work and is discarded. Each fresh pair and each transition from overlap to a gap resets the recurrent state. A zero-force prediction inside an overlap leaves that state intact.

Each run advances 8,000 semi-implicit steps of 2 µs, or 16 ms. The final 2,000 post-step states span 4 ms. A case counts as settled if it completes, stays closed throughout those final 4 ms, has RMS overlap error at most 10% of q and has RMS speed at most 5% of V = q sqrt(kn / m). These are diagnostic thresholds selected before scoring. Both scales are strictly positive and independent of how close the analytical final velocity gets to zero.

## Interpreting the CSV

* `eq_um`, `kn_n_m`, `mred_kg` and `load_mN` give q, kn, m and L in the indicated units.
* `steps` counts accepted steps. `failed` flags an early stop on nonfinite normal force or state, absolute signed overlap reaching the smaller radius, or speed above 100 V. These cutoffs limit extreme excursions. Incomplete cases have empty tail statistics and `settled=0`.
* `openings` counts transitions out of contact over the entire run. `tail_open_fraction` measures the fraction of final samples with x ≤ 0. An early opening does not rule out later settling.
* `peak_um` includes the largest finite overlap observed, including a possible threshold crossing. `tail_mean_um` is signed. `tail_rmse_rel` is the RMS of (x − q) / q. `tail_vrms_m_s` and `tail_vrms_rel` give RMS speed in m/s and relative to V.
* `max_excess` is the maximum positive part of (½ m v² − L x) / (½ kn q²) over accepted steps. L x is the net external work on the pair since first touch. Positive excess means kinetic energy alone exceeds that work. The denominator is the analytical equilibrium spring energy. The console counts cases above 0.001 to allow a small numerical tolerance. This diagnostic can miss energy creation hidden by prior dissipation or unobserved internal energy. It is scored separately from settling.

## Fixed controls

| Control | Early stops | Opened at least once | Excess above 0.001 | Settled out of 48 |
|---|---:|---:|---:|---:|
| Analytical spring and damper | 0 | 0 | 0 | 48 |
| EXAMM 955 | 20 | 35 | 35 | 0 |
| EXAMM 965 | 0 | 33 | 32 | 0 |
| Fixed GRU | 0 | 12 | 12 | 13 |

EXAMM 965 completed every run yet never met the settling criteria. Finishing the integration alone gives little assurance about equilibrium. These are synthetic, axially constrained, millisecond-scale contacts. Extrapolating to a loaded bed would require multi-contact tests with free tangential motion, spin and a separately validated timestep.
