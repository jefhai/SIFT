# EXAMM‑13 · Equal-load vertical transport

[Fixture](Fixture.h) · [Independent DEM replay](Reference.cpp) · [Packaged solver host](Run.cpp) · [Scoring](Report.py)

This is a controlled test of how a model supports a known mass and responds to a sudden stop. It eliminates different initial pickup quantities. It deliberately simplifies the load to separated vertical columns on a solid crossbar. The full bed, variable slots, lateral transfer and rolling need separate experiments.

## Fixed protocol

- Use the same 144 upper-bed grain IDs in every condition. Select the highest centres within each radius class, breaking ties by ID. In ascending radius order the counts are 32, 30, 29, 24, 17, 9 and 3. The aggregate mass at 1,600 kg/m³ is **0.648153 g**. Relocation preserves all radii and the 1,850,398-grain population. Every other particle retains its original index and starting position.
- Use a 12-slat scoop held level at (0, 100, 0) mm. Place three rows of columns on the solid rear crossbar. Width eight means eight stacks per row, six grains per stack. Width sixteen means sixteen stacks per row, three grains per stack. Columns have 3.2 mm spacing, greater than the largest grain diameter. The reference columns have no horizontal perturbation. This is a symmetric vertical transfer test, so lateral drift in a candidate contributes directly to position error.
- Prepare the initial placements for 250 ms with a damped DEM settle inside temporary lateral guides. Discard translational and angular velocity and shear histories. Round initial centres and radii to float32 for the common start. Neither the guides nor the extra settling damping remain in any scored run. Each solver starts with its usual internal activity and memory defaults. This includes the initial sleeping state of the local TRACE implementation.
- Hold 37.5 ms, translate vertically at **0, 130 or 260 mm/s** for 250 ms, then hold another 100 ms. There is no acceleration ramp or input smoothing. The final commanded heights are 100, 132.5 and 165 mm. The two stationary trajectories are controls. The four moving trajectories are the primary cases.
- Record frame zero plus 31 noninitial frames, spaced 12.5 ms apart. Lift onset is frame 3 and the endpoint is frame 23. Six nominal 480 Hz ticks equal five 400 Hz samples. Every solver receives the same endpoint in the same frame. EXAMM sample counts are checked on each submission. The test deliberately includes GPU readback and is unsuitable for measuring frame time.

## Independent numerical reference

The CPU simulation advances only the 144 lifted grains in double precision. It uses exact all-pairs distances, gravity of 9.80665 m/s², linear normal stiffness of 36 N/m, tangential history at 45% of normal stiffness, relative surface velocity including spin, damping, friction and torque. Grain friction is 0.56 and support friction is 0.38. It checks the physical rear crossbar and rear wall. An exception stops the replay if a reference grain reaches the slot zone, leaves the side footprint, or falls near the original bed. The chosen geometry isolates the moving deck from all other obstacles.

The scorer uses **320 microsteps per 2.5 ms interval**, or 7.8125 µs per microstep. All six conditions are also replayed from the same initial state with 80 and 160 microsteps, and with double stiffness at 320 microsteps. The time series in refinement.csv reports RMS centre differences in millimetres. On the four moving branches, the maximum 160-versus-320 RMS at the stop was 0.00331 mm. The maximum across the entire motion including rebound was 0.11954 mm. Doubling the stiffness changed centres by as much as 0.6333 mm RMS. Material uncertainty therefore matters when interpreting small changes. These trajectories are synthetic references without experimental litter calibration.

At 260 mm/s the two independently integrated reference loads rose about 3.53 mm in P95 height after the stop. At 130 mm/s they rose 0.91–0.97 mm. Both heights retained all 144 grains. No reference grain overlapped a neighbour by more than 10% of their combined radii at the stopping frame.

## Scoring fixed before running the candidate

Compute the Euclidean squared error in millimetres for every original grain ID at every noninitial frame, average over all 144 × 31 observations in a case, then take the square root. Average the four moving-case RMSEs equally for the primary score. Report the two stationary cases separately. A relative reduction of 30% corresponds to a score at most 0.70 times that of **SIFT’s local TRACE DLL** on those same cases. This comparison does not evaluate the authors’ Sand model. The four cases share the same grain IDs. They do not constitute four independent material samples.

The secondary checks use all IDs, including any that leave the scoop. Velocity error is a finite difference of position error over each 12.5 ms sample interval. P95 is computed over the centres relative to the commanded deck, including departing grains. Rebound is the largest P95 from the stop through +100 ms minus P95 at the stop. Held mass counts only centres over the nominal 106 × 128 mm footprint and above the floor. Each grain with peer overlap beyond 10% of combined radii contributes once to the deep-overlap mass fraction. Pairs beyond 50% are counted once per unique pair. Both overlap metrics inspect the experiment’s 144 IDs. A payload-to-bed vertical clearance at or below zero indicates loss of guaranteed separation from the rest of the bed. Investigate such cases before interpreting against the isolated reference.

## Results with frozen DLLs

[Case scores](Results/cases.csv) · [Averages](Results/summary.csv) · [Every sample](Results/frames.csv) · [Drainage](Results/drainage.csv) · [Reference sensitivity](Results/refinement.csv) · [Binary hashes](Results/binaries.csv) · [Trajectory hashes](Results/hashes.csv)

| Moving cases | Position RMSE, mm | Velocity RMSE, mm/s | Mass at stop, g | Mass 100 ms later, g | Mean deep-overlap mass during lift | Absolute P95 rebound error, mm |
|---|---:|---:|---:|---:|---:|---:|
| DEM | 0 | 0 | 0.648 | 0.648 | 0% | 0 |
| Compact TRACE | 4.459 | 61.85 | 0.647 | 0.646 | 4.98% | 1.460 |
| EXAMM‑12 | 18.934 | 168.70 | 0.549 | 0.525 | 10.71% | 0.989 |
| EXAMM‑13 | 20.957 | 188.37 | 0.515 | 0.475 | 1.51% | 0.492 |

**The accuracy target was 3.121 mm or less.** All three solvers stayed within 0.0001 mm RMSE in the stationary controls. Across all reference samples, the largest 80 versus 320 microstep difference was 0.1382 mm or less. Doubling stiffness changed positions by up to 0.6333 mm. These checks address numerical and material sensitivity, and do not validate the reference against measured litter.

![Fast vertical transfer](Results/Transport-260.svg)

[Slower lift](Results/Transport-130.svg) · [Stationary controls](Results/Transport-0.svg)

### Why version 13 lost accuracy

In an exploratory split of the original score, mean cumulative position RMSE through the first 100 ms of lift was 2.095 mm for EXAMM‑13, 2.275 for EXAMM‑12 and 3.321 for compact TRACE. These values include the pre-lift hold. That early advantage disappeared before braking. In EXAMM‑13, centres first moved forward of the rear crossbar 37.5–100 ms after lift onset. The first centres below deck appeared at 75–125 ms. The abrupt stop occurred at 250 ms.

At the stop, 12–36 of the 144 centres were below deck, depending on the case. Those grains contributed **94.82% of the squared position error**, averaging the four per-case fractions equally. Every sampled centre below the deck was forward of the bar. Spreading toward the slots and draining is consistent with these readings. The 12.5 ms sampling cannot establish the path between samples.

The lifted population lost guaranteed vertical separation from the bed at 200–262.5 ms in all four moving EXAMM‑13 cases. The lowest measured clearance was −8.16 mm. Shared height ranges permit interaction without proving it. The late errors can include contact with the original bed. The reference columns are exactly vertical and stay on the solid bar. A comparison with perturbed packing on both a solid plate and a slotted plate would separate support errors from the reference's unusual symmetry. Retain departing IDs in every score.

## Reproduction

Use Windows, LLVM-MinGW, Python with NumPy, a D3D11 GPU, and frozen TRACE, EXAMM‑12 and EXAMM‑13 assets with identical Bed.bin. From this directory, use a fresh scratch output path. The GPU host refuses an existing capture folder. It copies each module and shader into an isolated root and writes the relocated bed only there. It verifies the common initial state and radii. No original assets change.

~~~powershell
$work = '../../../../Checks/Examm13/Reference'
$assets = (Resolve-Path '../../../Assets/StreamingAssets/Approaches').Path
New-Item -ItemType Directory -Force -Path $work
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Reference.cpp -o "$work/Reference.exe"
clang++ -std=c++20 -O3 -static -municode Run.cpp -ld3d11 -ld3dcompiler_47 -o "$work/Run.exe"
& "$work/Reference.exe" "$assets/05-TRACE/Bed.bin" "$work/DEM"
& "$work/Run.exe" $assets "$work/DEM" "$work/Final"
python -B Report.py "$work/DEM" "$work/Final" "$work/Results"
python -B Plot.py "$work/Results" "$work/Results"
~~~

The DEM folder contains two seed files of 144 little-endian records, each one uint32 ID and four float32 values in metres, and six trajectory files. Each trajectory has 32 × 144 × 4 float32 values in fixed seed order, storing world XYZ and radius in metres. The native host writes the same layout for the three solver arms. The report emits per-frame diagnostics, per-case scores, grouped means, numerical reference checks and file hashes. Record the exact frozen binary hashes with any published comparison.
