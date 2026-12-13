# Independent 400 Hz DEM corpus

[Generate.cpp](Generate.cpp) creates 1,000 new 3D scenes with 144 grains each. Every scene contains 97 observations over 0.24 s. The [manifest](manifest.csv) fixes the split before any window sampling. The [input archive](Inputs) stores the generator seed and parameters in one named directory per simulation. No geometry describes a particular scoop.

| IDs | Split | Cases | Pulse cases | Grain transitions |
| --- | --- | ---: | ---: | ---: |
| 0001–0800 | Training | 800 | 240 | 11,059,200 |
| 0801–0900 | Validation | 100 | 30 | 1,382,400 |
| 0901–1000 | Test | 100 | 30 | 1,382,400 |

Each group of ten contains one Flight, Settled, Compressed, Lift, Incline, Slats, Bores, PulseWall, PulsePlate and PulseSlots scene. The seed is 240172901 plus 104729 times the zero-based scene index. This range is disjoint from [EXAMM - 9](../../12-EXAMM-9/Data/README.md). All 1,000 first-frame hashes differ. This corpus uses a fresh 400 Hz integration schedule throughout.

## Paired pulse targets

After a 40 ms preparation, each pulse scene clones its state, including angular velocity and tangential contact histories. The stationary clone keeps the starting pose. The driven branch moves a vertical wall, flat plate or slotted plate through a horizontal excursion of 3–9 mm, a return and a second pulse. Direction, rate, friction and initial packing vary. Flat and slotted plates also have up to 1.1 mm of vertical travel. The two branches have identical gravity, stationary boundaries, timesteps and grain properties.

Every microstep compares the actual force vector on each contact with the stationary branch. A change above 10⁻¹² N on the driven object starts a path. A changed pair force can extend the path only from a grain reached at an earlier microstep. Direct contact in either branch takes precedence. Labels accumulate up to the end of the current interval. A previously relayed grain can become direct later. This is evidence of a changed force path. A path alone does not quantify the effect of any one contact or imply that force is still propagating.

| Training cases | Direct intervals | Relayed intervals | Relayed with response over 40 µm | Relayed IDs never direct |
| --- | ---: | ---: | ---: | ---: |
| 80 PulseWall | 166,662 | 908,195 | 699,413 | 9,735 |
| 80 PulsePlate | 651,486 | 420,797 | 320,429 | 3,730 |
| 80 PulseSlots | 688,476 | 376,864 | 280,004 | 3,429 |
| **Total** | **1,506,624** | **1,705,856** | **1,299,846** | **16,894** |

### Binary interface

All arrays are little-endian float32 without headers. Time is the first dimension. The [geometry helpers](Surface.h) share the training extractor’s pose convention.

- `particles.bin` has shape [97, 144, 4] and stores world xyz and radius in metres.
- `pose.bin` has shape [97, 5] and stores centre xyz in metres followed by pitch and yaw in radians. Local boxes store xyz centres and xyz half widths. Non-panel cases park the dummy geometry at 250 mm.
- Pulse-only `transfer.bin` has shape [96, 144, 4]. Channel zero is 0 for no path, 1 for any direct force and 2 for relayed only. The remaining channels are the driven **interval displacement minus stationary interval displacement** in mm, aligned to transitions 0→1 through 95→96. Subtract the cumulative difference from the driven position to recover the stationary path. This file is supervision only, never a runtime input.
- `input.json` is written last. The compact archive excludes generated diagnostics and all binary trajectories. [hashes.csv](hashes.csv) contains SHA-256 digests for each initial frame and all three output files when applicable.

## Physics and numerical limits

The independent CPU teacher integrates translation and spin in double precision with semi-implicit Euler, 80 microsteps of 31.25 µs per observation. Radii span 0.72–1.17 mm at 1,600 kg/m³. Gravity is 9.80665 m/s². Linear normal stiffness is 36 N/m with a tangential spring at 45% of that. Normal and tangential damping coefficients are 0.42 and 0.14 times the square root of normal stiffness times reduced mass. The spring is projected into the contact plane. Separation clears its history. The solver clips tension, limits tangential force and applies torque from relative surface motion. Pair friction is 0.56 and wall friction varies from 0.28 to 0.62. The five stationary boundaries form an open box. A neighbour list with 0.55 mm skin rebuilds after half-skin travel.

These are synthetic soft spheres. Material properties lack physical sample calibration. The model omits rolling resistance and uses only the nearest moving box at a rim. Compressed cases begin with 12–42% height reduction, half after 80 ms of settling. Stress cases can have severe overlaps. A moving panel pinching grains against another surface produced a peak overlap exceeding a radius in some training scenes. The [diagnostic](summary.json) divides overlap by one radius against a surface or summed radii for a pair and includes preparation. The training trajectories show no centre below the floor at recorded times. No rollout stability or real-world accuracy claim follows from the local checks.

[Refine.cpp](Refine.cpp) copies complete states from one training example per family at steps 0, 10, 24, 48, 72 and 95. Across 60 one-step [replays](refinement.csv), the median RMS centre difference fell from 0.343 µm at 80 versus 160 microsteps to 0.161 µm at 160 versus 320. The corresponding 95th percentiles were 1.527 and 0.740 µm. All 60 differences decreased. For all 240 training pulses a [separate stationary replay](hold-check.csv) agreed with the reconstructed path within 0.002 µm. Validation and test files were checked for shape, finiteness, trajectory uniqueness and label consistency. Summary dynamics use training cases only.

## Rebuild

Use a fresh output path, LLVM MinGW and Python with NumPy. The generator accepts output directory, substeps, case limit and worker count. Existing completion markers resume a matching run. Floating-point differences on another compiler may change chaotic trajectories.

```powershell
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Generate.cpp -o Generate.exe
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Refine.cpp -o Refine.exe
.\Generate.exe run 80 1000 4
python Verify.py run --out run/audit
.\Refine.exe run run/audit
```
