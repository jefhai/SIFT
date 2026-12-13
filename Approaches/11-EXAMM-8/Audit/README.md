# Why EXAMM - 7 struggled under load

**The pair decoder excluded much of the impulse required by its own DEM references.** Even an oracle choosing the best allowed output independently for each held-out pair would leave 95.91% of the observed mean error. Larger networks alone have little room to improve that specific metric. This result concerns the [recorded pair task](../../10-EXAMM-7/Evolution/README.md). It places no bound on whole-bed performance or on alternative prediction targets.

## What the decoder could represent

[Replay.cpp](Replay.cpp) runs the frozen pair and wall exports on recorded inputs. [Analyze.py](Analyze.py) computes error against the original DEM labels before neighbourhood weighting. The metric is the mean Euclidean impulse residual in the transported contact frame, in nN·s.

| Held-out pair intervals | Rows | Analytical control | EXAMM - 7 | Best allowed output |
|---|---:|---:|---:|---:|
| All | 2,258 | 1,246.69 | 1,177.25 | 1,129.07 |
| Three impact families | 136 | 767.37 | 450.40 | 80.39 |
| LoadedRest | 240 | 692.62 | 680.66 | 680.18 |
| DensePocket | 589 | 614.05 | 602.12 | 599.21 |
| ScoopCorner | 255 | 6,385.32 | 6,172.26 | 6,114.44 |

The [decoder](../../10-EXAMM-7/Evolution/Pair.hlsl) permits a nonnegative normal impulse N and one opposing-slip magnitude T. With reduced mass m, approach speed u, slip speed s, positive overlap d, interval Δt, stiffness k and fitted friction μ, its output region is

```text
V = max(10⁻⁸, hypot(u, d / Δt))
0 ≤ N ≤ m min(2V, u + hypot(u, d √(k/m)))
0 ≤ T ≤ min(μN, 2ms / 3.5)
```

Project each target (Jn, −Jt) onto this polygon and include the unrepresentable transverse component Js in the distance. The nearest point can increase N to admit more shear. The original sequential training projection fixes N first and yields 1,129.10 nN·s. An independent check of every polygon edge agreed with the joint projection within 10⁻¹² nN·s. [Full breakdown](pairs.csv) · [Checks](summary.json)

- The normal ceiling falls short by more than 10⁻¹³ N·s on 1,784 rows, including every LoadedRest row. The best possible reduction against the control is 9.43% on this task.
- Removing just the stored-energy ceiling gives a floor of 1,122.17 nN·s. Removing just the speed ceiling gives 1,046.79. Relaxing both gives 230.02. These hypothetical bounds isolate restrictions. They provide no stability guarantee.
- The solver’s additional work limit would force zero normal impulse on 925 positive targets if applied to these starting features. The solver reconstructs features after prediction and separately corrects positions. This diagnostic does not measure missed collisions in the simulation.

## Why predict net motion

For each grain and interval, sum the recorded world-space grain and wall impulses, then compare the magnitude with the sum of their individual magnitudes. Across 1,264 intervals involving two or more grain contacts, **92.46% of gross impulse cancelled** by this measure. Median displacement was 0.00298 radii. In LoadedRest, mean gross impulse was 1,336.51 nN·s while the measured momentum change including gravity and applied load was effectively zero. [Balance by fixture](balance.csv)

This supports testing one net displacement per grain under changing load. Displacement alone cannot establish force accuracy. Check drift, penetration, energy, momentum and response after unloading on independent trajectories.

## Training coverage and history

- The [pair selection](coverage.csv) kept 2,660 of 4,410 training intervals across 66 simulations. Of these, 2,218 involved multiple grain contacts but the dense fixtures had only 11 grains. The largest selected fine-step overlap was 6.31% of summed radii, and only 0.71% in DensePocket. In [three archived full-bed trials](bed.csv), 9,743–32,105 pairs exceeded 50% at frame 74. The trials are snapshot counts, while training uses within-interval peaks.
- Only 177 selected training rows involved positive moving-tool impulse on either endpoint, down from 574 available. The 285 such test rows contributed 63.39% of total pair error. Tool and grain contacts can occur at different times within one interval. The [reference exporter](../../08-EXAMM-5/Data/README.md) also includes unexpected contacts. In 205 test rows, a starting gap and closing-speed extrapolation alone would miss actual contact.
- The Δ-RNN produced one distinct packed state for each of 259 observed damping and age combinations. Clearing only that scalar while keeping the reuse flag gave 1,177.23 nN·s. Clearing the flag too gave 1,175.61. Stored history showed no aggregate accuracy benefit in this replay. The flag also changes other inputs.

## Walls, constraints and feedback

The [wall model](../../10-EXAMM-7/External/README.md) trained separately on 3,698 plate candidates and 4,096 single-sphere plane impacts. Only 32 positive plate training rows had three or more nearby grains. On 852 positive plate test rows the raw normal MAE was 0.07529 m/s. Applying [wall velocity limits](../../10-EXAMM-7/Surface.hlsl) to the same inputs raised it to 0.10664 m/s. On 705 rows the integrated target exceeded twice the initial positive closing speed. [Plate diagnostics](walls.csv) exclude runtime detection, sticking and geometric projection.

The [runtime solver](../../10-EXAMM-7/Contacts.hlsl) still supplies contact detection, directions, impulse limits, overlap correction, support, damping and sleep. [Neighbour weighting](../../10-EXAMM-7/Data/README.md) scales responses down and reduced recorded net impulse error by 0.33%. Neither this fit nor the pair search optimized full-bed trajectories.

Across 30 [2D Sand runs](rollouts.csv), mean RMSE at the same fifteen 20-step endpoints was 0.01637 with resets and 0.17976 uninterrupted. The first window matched exactly. In 3D, 52 of 100 runs exceeded twice the reference peak kinetic energy. These [CPU transfers](../../10-EXAMM-7/Paper/README.md) differ from the simulator in spin, scale and integration. They demonstrate sensitivity to feedback without identifying a unique cause.

## Reproduce

Run from the Sift root with Python, NumPy and LLVM-MinGW clang++. The script checks frozen model hashes, pair input hashes and archived aggregate errors. It trains no models and runs no GPU jobs. The tables use prior EXAMM - 7 test results for diagnosis. Keep new evaluation trajectories separate.

```powershell
$src = 'Approaches/11-EXAMM-8/Audit'
$out = 'Checks/Examm8/Audit'
New-Item -ItemType Directory -Force $out | Out-Null
clang++.exe -std=c++20 -O2 -ffp-contract=off -static "$src/Replay.cpp" -o "$out/Replay.exe"
if ($LASTEXITCODE -ne 0) { throw 'Replay build failed' }
python -B "$src/Analyze.py" "$out/Replay.exe" --out "$out/repeat"
```
