# Compact trajectories for EXAMM - 9

This independent CPU teacher generates 1,000 three-dimensional scenes. Each scene contains 144 spherical grains and 96 transitions at 120 Hz. [manifest.csv](manifest.csv) fixes the split before sampling. Seed and first-frame SHA-256 checks distinguish all 1,000 packings. No window crosses cases. [Inputs](Inputs) contains an indexed JSON file for each run. The seed and [generator](Generate.cpp) specify the initial grain states and motion law.

| Cases | Split | Per family | Grain transitions |
| --- | --- | ---: | ---: |
| 0001–0800 | Training | 80 | 11,059,200 |
| 0801–0900 | Validation | 10 | 1,382,400 |
| 0901–1000 | Test | 10 | 1,382,400 |

Families rotate every ten scenes. Flight includes random linear and angular velocity. Settled gets 0.1 s of preparation. Compressed shortens the initial bed vertically by 12–42%. Release first settles and then shortens it by 22–46%. Both clear velocity and contact histories before recovery. The remaining six families exercise a solid lift, incline, parallel slots, square holes, lateral push and turn. The support poses use random heading, time scale, offset and, where applicable, pitch. The training split records panel contact in all 480 moving cases. [summary.json](summary.json) reports training diagnostics. Validation and test payloads were checked for integrity and uniqueness.

## Coverage and limits

The [shake benchmark](../Shake/Review.cpp) spaces 3 mm bars at 109 mm divided by the bar count plus one. A 21-bar pitch of 4.955 mm leaves **1.955 mm** free. The 80 parallel-slot training cases span 1.475–3.791 mm of clear width. Six lie within 0.2 mm of that target. The 12-bar clearance of **5.385 mm** lies beyond this range. Training plates use 1.1 mm thickness, two slots or four square through-holes and a 13.6 mm footprint. The full tool, its ribs, long gaps, retained pile and repeated shaking are separate transfer tests. Grain diameters here span 1.44–2.34 mm. A diameter below a gap is a geometric possibility for passage, insufficient to predict mass throughput.

These are synthetic targets for a specific compliant-sphere model. Spring and friction parameters are modelling choices without experimental calibration to a litter sample. Severe initial compression and moving plates pinching grains against side walls can force large overlaps. The worst training Push contact exceeded one grain radius. The diagnostic divides overlap by radius for a wall and summed radii for a pair, across all microsteps including preparation. No recorded training centre was below the floor at an observation time. A nearest-box simplification allows a single moving-surface response even near two rims. Rotation uses spherical inertia without a rolling-resistance couple. This corpus alone cannot establish real-material accuracy, literature benchmark equivalence or long-duration stability in a full bed.

## Teacher and files

* Double precision, semi-implicit Euler, 224 steps per observation (37.20 µs each). Gravity is 9.80665 m/s². Density is 1,600 kg/m³. The open box has five stationary faces with horizontal half-widths of 8.4–11.5 mm.
* Normal stiffness is 36 N/m and tangential stiffness is 45% of that. Damping coefficients are 0.42 and 0.14 times the square root of normal stiffness times reduced mass. The solver clips tensile normal force, projects stored tangential displacement into the contact plane, includes surface spin, applies Coulomb limits and clears separated contacts. Pair friction is 0.56. Wall and plate friction share a draw from 0.28–0.62. A 0.55 mm neighbour-list skin is rebuilt at half-skin travel.
* Each output folder contains little-endian float32 arrays without headers. `particles.bin` has shape [97, 144, 4] with x, y, z and radius in metres. `pose.bin` has shape [97, 5] with centre xyz, pitch and yaw in radians. The floor is y = 0. [Surface.h](Surface.h) provides local transforms and a nearest-surface query for the training window. Cases without a moving surface park the dummy pose at 0.25 m. Local boxes store centres followed by half widths.
* The output `input.json` completion marker also logs diagnostics. The archived inputs omit those diagnostics. [hashes.csv](hashes.csv) records the original initial-frame, trajectory and pose digests. Floating-point variation across compilers can grow over long rollouts.

## Resolution check

[Refine.cpp](Refine.cpp) clones complete double-precision states, including contact history, at intervals 0, 10, 24, 48, 72 and 95 in one training case per family. It advances each clone 1/120 s. Across all 60 [comparisons](refinement.csv), the median RMS Euclidean centre difference fell from **0.390 µm** for 224 vs 448 substeps to **0.190 µm** for 448 vs 896. The corresponding 95th percentiles were 10.34 and 4.58 µm. All 60 differences decreased. The largest 224 vs 896 difference was 44.25 µm during compressed-bed release. This is a local integration check. It does not bound accumulated trajectory drift. A separate rebuild reproduced both binary hashes for the first ten training scenes.

## Rebuild

From this folder, use a fresh output directory and Python with NumPy. The recorded run used LLVM MinGW on x86-64. The generator arguments specify the directory, substeps, maximum number of new cases, and CPU workers. Existing completion markers resume that same configuration.

```powershell
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Generate.cpp -o Generate.exe
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Refine.cpp -o Refine.exe
.\Generate.exe run 224 1000 5
python Verify.py run --out run/audit
.\Refine.exe run/audit/refinement.csv
```
