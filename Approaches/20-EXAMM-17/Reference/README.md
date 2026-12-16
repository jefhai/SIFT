# EXAMM‑17 independent DEM reference

**The prepared cone retained a 22° slope on both surfaces. The recorded discharge formed a shallow mound on the mat and widely scattered grains on the bare floor.** These results describe the specified soft spheres and surfaces. There is no physical litter calibration here. The large impact indentations below limit how confidently this comparator can be used to rank learned models.

## Matched measurements

Use [dem.csv](dem.csv) with `hz=24000`, `kScale=1`, and the times below for a common comparison. A snapshot uses the entire active population. Radii and heights are in mm.

| Fixture | Surface | Time (s) | Within 50 mm | Above floor layer | R50 | R90 | Top 99th | Apparent slope | R² |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cone | Bare | 4 | 7,407 | 5,846 | 27.11 | 43.46 | 19.94 | 22.05° | .987 |
| Cone | Mat | 4 | 7,412 | 5,846 | 27.09 | 43.46 | 19.89 | 22.03° | .987 |
| Discharge | Bare | 3 | 1,261 | 494 | 77.35 | 299.48 | 5.45 | Unresolved | .002 |
| Discharge | Mat | 3 | 3,414 | 2,346 | 39.00 | 77.74 | 11.02 | 7.90° | .970 |

The prepared cone starts with a fitted 22.22° slope. Its nominal 24° cut defines which discrete layers to include. Holding a prepared pile tests stability. It does not determine the material’s maximum stable angle. The bare discharge has almost no linear trend in the central profile. The raw signed fit in the CSV should not be interpreted as an angle of repose.

The supplementary [column release](column.csv) starts 5,555 stationary grains in a 22-layer cylinder of centre radius 20 mm. After three seconds, the bare and mat runs give R90 of 173.71 and 84.20 mm and fitted slopes of 10.84° and 13.59° respectively. The bare case still had 2.93 mm RMS translation during its final second. This is a separate collapse diagnostic.

## Inputs and alignment

- [pour.json](pour.json) contains all 5,043 recorded IDs in injection order from the 120,000-grain, 150 RPM replay. Each of 133 batches is injected at the beginning of a 25 ms interval. Time zero in the discharge results follows the last interval, 3.325 s from the start. The median incoming horizontal speed is 0.297 m/s and median vertical speed is −1.853 m/s. Two same-batch pairs already overlap slightly at injection. The input is preserved.
- Each row stores XYZ and radius, then four slots each for velocity, rolling surface speed and recurrent state. [run.py](run.py) restores position, radius, translation and spin at the recorded float32 precision. The DEM starts new physical contact histories and ignores the neural channels. Its arithmetic after loading is binary64.
- The cone uses the replay’s 12 close-packed layers, radius 1.2 mm, spacing 2.401 mm, initial cut radius 52 mm, and 7,557 grains. Cone and column centre on (2, 0) m. The discharge centre is the mean projected ballistic impact position (0.461188515, 0.007755549) m. That fixed origin is shared across materials and methods.
- The only boundary is an open horizontal floor at −6 mm. Gravity is 9.81 m/s² and density 1,600 kg/m³. No auger or basin contacts are evaluated after injection.

## Contact mechanics

[dem.cpp](dem.cpp) maintains a vector shear spring and previous normal for **each** touching pair and floor contact. It transports each spring into the new tangent plane, includes angular velocity at both contact points, applies equal and opposite pair forces at a common point, and integrates translation and rotation using semi-implicit Euler. A 1 mm Verlet skin triggers a neighbour rebuild when any grain moves over half the skin. Surviving pair histories are retained. Every step evaluates contact forces, without a learned response, sleep switch, velocity cap or positional projection.

| Interface | Static μ | Sliding μ | Rolling μ | Restitution target | Normal stiffness (N/m) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Grain pair | .56 | .448 | .04 | .20 | 36 |
| Bare | .42 | .32 | .025 | .45 | 52 |
| Mat | .85 | .70 | .08 | .05 | 14 |

The normal spring and dashpot truncate at zero force. Damping is `2ζ√(k m*)` with reduced mass `m*`. Bisection solves `e = exp(−2ζ A)` at first zero force, using `A = acos(ζ)/√(1−ζ²)` below critical damping, 1 at critical damping and `acosh(ζ)/√(ζ²−1)` above it. The tangential stiffness is `0.45 k` and damping `0.14√(k m*)`, following the EXAMM‑16 fixture convention. If static friction is exceeded, the force is limited to the sliding value and the spring adjusted accordingly. Rolling moment opposes relative rotation tangent to the contact and is bounded by `μroll Fn R*` and the angular impulse to stop it. The chosen rolling radius is the reduced radius for pairs and the grain radius at the floor. The compliant floor uses a full-radius tangential moment arm.

## Numerical sensitivity

| Check | Frequency | Bare discharge R90 (mm) | Mat discharge R90 (mm) | Bare top 99th (mm) | Mat top 99th (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nominal | 12 kHz | 309.52 | 79.42 | 5.77 | 10.87 |
| Nominal | 24 kHz | 299.48 | 77.74 | 5.45 | 11.02 |
| Nominal | 48 kHz | 297.64 | 77.79 | 6.36 | 11.08 |
| All stiffnesses ×9 | 36 kHz | 388.9 | 100.99 | 4.99 | 9.72 |

Refinement from 24 to 48 kHz changed R90 by under 1% on both surfaces. The bare within-50 count changed from 1,261 to 1,615. Local accumulation remains timestep-sensitive. The 36 kHz probe triples the 12 kHz frequency to preserve the ratio of timestep to the stiffer contact period. Stiffness changes spread appreciably. At 24 kHz, maximum wall indentation reached 88% and 107% of the grain radius, and pair overlap reached 39% and 31% of the summed radii on bare and mat respectively. Deep compression during fast impacts makes these parameters unsuitable for inferring real grain stiffness. At 4 s, cone R90 differed by less than 0.05 mm between 12 and 24 kHz. At 0.5 s, the bare cone’s R90 stayed within 0.01 mm across 12, 24 and 48 kHz.

At 12 kHz, the final second of ten seconds of settling gave RMS displacements of 0.0069 and 0.0062 mm for the bare and mat cones, and 0.0062 and 0.0071 mm for the corresponding discharges. These values measure residual motion. There is no claim of exactly zero creep. The rolling law leaves rotation about the contact normal free, so axial spin can retain kinetic energy after translation settles.

The isolated 1 m/s collision checks use 1.2 mm spheres. Measured restitution for pair, bare and mat was 0.1756, 0.4343 and 0.0418 at 24 kHz, improving to 0.1879, 0.4421 and 0.0459 at 48 kHz. At 1 MHz those values were 0.1994, 0.4496 and 0.0498. These tests expose finite-step error directly.

## Metrics and reproduction

[metrics.py](metrics.py) accepts `stats(p, v, q, center, previous=None)` with Nx4 XYZ/radius, Nx3 velocity, Nx3 angular velocity times radius in SI units, an XZ centre, and optional earlier XYZ or XYZR in identical ID order. Each percentile uses the element at floor((N−1) p) in ascending order. Distances are in mm and speeds in mm/s.

- `within50` counts centres strictly inside 50 mm. `offFloor` counts bottom clearance over 0.1 mm. `r50` and `r90` use horizontal distance. `top99` uses grain-top height.
- `vh50` and `vh90` are horizontal speed percentiles. `rest` counts horizontal speeds under 1 mm/s. `rms` uses full 3D translational speed. `energy` includes translation and spin in joules. `creep` measures RMS 3D displacement from one second earlier.
- `angle` fits the 95th percentile top in consecutive 4 mm annuli against their midradii, from 4 mm through the last complete bin inside min(R90, 64 mm). It requires at least four bins with at least 12 grains each. The signed angle is atan(−slope) in degrees. `r2` describes the linear fit.
- `peakWall` and `peakPair` repeat each run’s maximum indentation fractions across all its rows. Snapshots occur every 0.5 s. Missing measurements are blank.

From this directory with LLVM-MinGW, Python and NumPy on Windows, use an empty scratch directory. Each worker runs one independent simulation. The C++ tests check restitution refinement, linear and angular momentum, sliding, rolling, stored static shear, normal rotation, pair continuity during neighbour rebuild and a gravitational drop.

~~~powershell
$work = Join-Path $env:TEMP 'SIFT-DEM17'
New-Item -ItemType Directory -Path $work -Force | Out-Null
& clang++.exe -std=c++20 -O3 -march=native -ffp-contract=off -static '-Wl,--threads=1' test.cpp -o "$work/test.exe"
if ($LASTEXITCODE) { throw 'Test build failed' }
& "$work/test.exe"
if ($LASTEXITCODE) { throw 'Mechanics tests failed' }
& clang++.exe -std=c++20 -O3 -march=native -ffp-contract=off -static '-Wl,--threads=1' dem.cpp -o "$work/dem.exe"
if ($LASTEXITCODE) { throw 'DEM build failed' }
& python -B run.py $work --jobs 4
if ($LASTEXITCODE) { throw 'DEM comparison failed' }
& python -B run.py $work --column --jobs 2
~~~

The scratch directory receives binary snapshots, `dem.csv` and `column.csv`. Add `--score` to recompute metrics from a completed set of snapshots. The included CSVs contain the measured reference runs. No model training or GPU driver is required.

