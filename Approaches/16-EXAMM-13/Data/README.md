# EXAMM‑13 · Independent transport data

[Generator](Generate.cpp) · [384 numbered experiments](Inputs) · [Manifest](manifest.csv) · [SHA‑256](hashes.csv) · [Training diagnostics](transport-train.csv) · [Verification](Verify.py)

## Design

The double-precision discrete element simulation runs independently of EXAMM, TRACE and Grain GPU. It uses generic moving supports. No full-scale scoop geometry or evaluation stroke enters the generator. Each run has 144 rotating spheres, one moving assembly, a stationary floor and four stationary walls. All 384 runs completed. [Refinement checks](#numerical-checks) quantify numerical and material sensitivity. Results describe synthetic spheres without calibration to physical litter.

| Input IDs | Use | Independent group seeds | Four paired branches per group |
|---|---|---:|---:|
| 0001–0256 | Training | 64 | 256 |
| 0257–0320 | Validation | 16 | 64 |
| 0321–0384 | Test | 16 | 64 |

A quartet uses the same geometry, random radius quantiles, commanded peak speed, initial centre layout and wall friction. The four branches combine **400 or 120 ms** of transport with **shipped or legacy radii**. Different radii change actual mass, packing and the settled state. The two durations of each radius mix have byte-identical initial coordinates and radii. This gives 192 distinct initial states. A quartet stays in a single split. Group seeds start at 1,300,000,313 and increase by 104,729. The tests include two unseen combinations, a perforated plate and a reversing corner. All splits use fresh seeds.

- **Shipped sizes.** Sample from the empirical histogram of the seven float32 radii in the 1,850,398-grain reference bed. Radii range from 0.545436 to 1.531339 mm. The 64 sustained training draws contain 2,056, 1,876, 1,894, 1,537, 1,057, 585 and 211 grains in ascending classes. Median total mass is 0.664 g.
- **Legacy sizes.** Reuse the EXAMM‑10 uniform 0.72–1.17 mm radius range. Median total mass is 0.861 g in the long training draws.
- **Movement.** Settle under gravity for 100 ms before saving. Observe another 40 ms at rest. Ramp from zero speed over 20 ms, then travel at 130, 180, 200 or 260 mm/s. Long lifts reach their endpoint at frame 176, short lifts at frame 64, starting with frame zero. Long abrupt lifts at 260 mm/s travel 101.4 mm including the initial ramp. At least 440 ms of additional observations follow the endpoint. Pulse, withdrawal and reversing fixtures move again during that period.
- **Geometry.** Flat platforms, back and side corners, slats with 1.35–3.45 mm gaps, inclined panels, braked lifts, horizontal pulses, lateral withdrawal and tilted slots. Braked lifts slow over the last 125 ms for long motions and 60 ms for short motions. Panel width and depth span 20.8–23.6 mm. Pitch amplitudes range from 0.06 to 0.24 radians, with random yaw.

## Teacher and limitations

The [EXAMM‑10 force model](../../13-EXAMM-10/Data/README.md) supplies the material assumptions. Here each moving box has its own contact history, so simultaneous corner contacts need not share a tangential spring. Friction limits tangential force using the normal load. The torque changes each sphere’s spin. Contact separation clears the corresponding spring. The teacher uses density 1,600 kg/m³, gravity 9.80665 m/s², normal stiffness 36 N/m, tangential stiffness 45% of normal, grain friction 0.56, and wall friction 0.28–0.62. It omits explicit rolling resistance and shape anisotropy. Independent contacts near adjacent box seams can overestimate support. The soft contact law allows significant overlap on hard impacts. The peak overlap field includes settling and all wall and grain contacts, using one radius at walls and combined radii for pairs.

Across all 64 long shipped-size **training** runs, 56 retained at least one centre above the nominal panel footprint at the stop. Every long open incline emptied and serves as a drainage control. Retained mass totalled 13.37 g across the 64 runs. At that instant none of this mass had any peer overlap deeper than 10% of combined radii. The peak normalized overlap anywhere and at any time in these runs nevertheless reached 0.836. One instantaneous statistic therefore cannot certify the entire trajectory. The median change in P95 height of the original load during the next 100 ms was 1.65 mm across nonempty cases, with different speeds and brake profiles pooled. The CSV records zero as a placeholder for height and rise when held_n is zero.

The archive holds generic trajectory targets. The new pulse family records the complete driven state, without the stationary clone and separate force-path annotations in the older pulse corpus. The old pulse labels remain a separate supervision source.

## Numerical checks

[Common-state replay](Refine.cpp) · [One observation](refinement.csv) · [Rebound history](rebound.csv)

Eighty semi-implicit Euler microsteps at 31.25 µs advance each 400 Hz sample. A neighbour list with 0.55 mm skin is rebuilt after any grain moves half the skin. Eight full-mix, sustained training runs at 260 mm/s, one per family, supply 64 common-state one-interval comparisons, including the onset and end of transport. Copy positions, velocities, angular velocities, tangential spring histories and neighbour state before varying step size. The median RMS difference across centres fell from 0.292 µm for 80 versus 160 steps to 0.138 µm for 160 versus 320. All 64 differences fell. P95 fell from 0.959 to 0.432 µm.

Starting one observation before the stop, replay through 100 ms after it. Across 328 matched endpoint observations the median difference fell from 0.0413 to 0.0201 mm. The maximum at 160 versus 320 was 0.224 mm. Individual trajectories diverged and refinement did not always reduce the final discrepancy. At 320 microsteps, doubling stiffness at the branch point changed centres by up to 2.31 mm RMS. This sensitivity probe keeps the inherited softer state at the branch. It is not a fully regenerated stiff-material run.

## Files and reproduction

Each numbered folder holds an input.json with seed, split, group, family, material, dynamic summaries and up to nine panel boxes. The seeded C++ generator fixes the remaining parameters. Only input metadata, hashes and tabular diagnostics are archived. The large little-endian float32 arrays stay in scratch storage. A completed folder has an input.json written after both binary files close.

| File | Shape | Units and convention |
|---|---|---|
| particles.bin | 353 × 144 × 4 | World XYZ and radius, metres |
| pose.bin | 353 × 5 | World centre XYZ in metres, pitch and yaw in radians |
| boxes inside input.json | Up to 9 × 6 | Panel-local centre XYZ and half-extents XYZ in metres |

From this directory use LLVM-MinGW, Python and NumPy with an empty output tree. Keep the same compiler and floating-point flags for the closest agreement. The generator accepts output path, microstep count and worker count. It resumes existing completion markers. Choose a fresh path for any parameter change.

~~~powershell
$work = '../../../../Checks/Examm13/Data'
New-Item -ItemType Directory -Force -Path $work
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Generate.cpp -o "$work/Generate.exe"
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Refine.cpp -o "$work/Refine.exe"
& "$work/Generate.exe" $work 80 3
python -B Verify.py $work "$work/audit"
& "$work/Refine.exe" "$work/audit"
~~~

Check the regenerated hashes against the archive. Verification checks shape, finiteness, invariant radii, mass, centre bounds, split membership, initial-state pairing, identical commands across size mixes and binary uniqueness. It reports transport metrics on training cases only. For the controlled equal-load comparison see [Reference](../Reference/README.md).
