# EXAMM - 11 training methods

A motion prediction of zero can describe a grain resting on a surface or a grain at the instant of release. EXAMM - 11 uses the geometry of nearby contacts and the previous motion of lower neighbours to distinguish those cases. A second question concerns a motionless pair that is already compressed. Its contact message can trigger a response even when the motion decoder returns zero.

**What changed.** The [EXAMM - 10 DEM network](../../13-EXAMM-10/Train/README.md), its recurrent topology, bed activation and [edge networks](../../13-EXAMM-10/Results/edge.md) are frozen. The new work fits small shared motion functions and calibrates support and routing thresholds. The architecture, observations, routing order, loss weights, training labels and sampling schedule are engineering choices. This fit runs no new topology search.

## Simulation inputs

[Scenes.cpp](Scenes.cpp) reuses the [double-precision DEM teacher](../../13-EXAMM-10/Data/Generate.cpp). Each of 120 simulations starts with 144 spherical grains. Density is 1,600 kg/m³ and radii range from 0.55 to 1.53 mm except in the uniform raft. The teacher integrates gravity, normal damping, tangential contact history and rotation over 80 microsteps per 2.5 ms observation interval. Each `trajectory.bin` is a little-endian float32 array of shape `[97, 144, 4]` in frame and grain order. The four channels are x, y, z and radius **in millimetres**. Frame zero is the initial state. The final observation is at 240 ms.

| Family and example | Initial conditions | Role |
|---|---|---|
| [Drop](Inputs/0001-Drop-train/input.json) | Separate, stationary grains at heights of 15–155 mm | First motion with no velocity history |
| [Arc](Inputs/0002-Arc-train/input.json) | Vertical speeds from −0.14 to +0.74 m/s and lateral components within ±0.033 m/s | Travel after one observed displacement |
| [Raft](Inputs/0003-Raft-train/input.json) | A touching 12 × 12 square of 1 mm radius grains | Lateral contacts without support below |
| [Column](Inputs/0004-Column-train/input.json) | 36 stacks, four touching grains high | Distinguish intact links from stationary support and learn delayed release |
| [Clearance](Inputs/0005-Clearance-train/input.json) | Floor clearance of 0–0.62 mm | Short-term rest near a boundary |
| [Remove](Inputs/0006-Remove-train/input.json) | Pairs with different contact inclinations and 0–0.19 mm gaps, some elevated together | Ambiguous support from a neighbour |

The new simulations contain no scoop or moving platform. `Remove` starts with constructed pairs. It does not withdraw a support during the trajectory. `height_m` is a scene-level random draw used where the generator specifies a shared height or offset. Reconstruct individual starting coordinates from the seed and family.

**Split by simulation.** Cases 0001–0084 train the models, 0085–0102 provide validation and 0103–0120 are reserved for testing. Each family contributes 14, 3 and 3 cases respectively. Seed `19565641 + 60733 × i` uses the zero-based case index. [index.csv](index.csv) records SHA-256 hashes of all 120 trajectories. The fit indexes every case, then loads only train and validation trajectories for fitting and diagnostics. No test scores are reported here.

Three sources from [EXAMM - 10](../../13-EXAMM-10/Data/README.md) supplement the new data. The original splits are 800 train, 100 validation and 100 test simulations. Settled examples supply dense contacts, compressed examples supply strong pair messages, and [32-step windows](../../13-EXAMM-10/Evolution/README.md) from moving walls, plates and slotted plates supply lateral motion. These older raw coordinates are in metres. The extracted displacements are in millimetres per sample.

## Fitting motion over time

[Fit.py](Fit.py) writes [fit.json](fit.json) and [Learned.hlsl](Learned.hlsl). A predicted displacement `u` represents motion over one 2.5 ms interval. Multiplying `u` by 0.4 gives interval-average velocity in m/s. The free-travel model uses a shared scalar persistence and two fitted coefficients along the prescribed vertical axis.

~~~text
u[k+1] = a × u[k] + (0, b + c × cold, 0)
p[k+1] = p[k] + u[k+1]

loss = sum over eligible samples of
       ||p_pred − p_teacher||² + 25 × ||u_pred − Δp_teacher||²
~~~

For a drop, the initial displacement is zero and `cold` is one on the first prediction only. Arcs start with the first measured displacement. The model feeds its own predictions forward for up to 71 steps. Scoring stops before the grain reaches 6 mm of floor clearance and never resumes after impact. Nine Gauss–Newton updates fit `a ≈ 1.000000002`, `b ≈ −0.06129156` and `c ≈ 0.03026269`. The vertical bias comes from the training trajectories. The model form assumes a constant vertical increment at a fixed cadence.

**Worked example.** Grain 0 in `0001-Drop-train` starts at 38.563812 mm. The first downward displacement is `b + c`. Subsequent displacements carry over the prior prediction. These are CPU calculations from the stored coefficients before any runtime contact layers.

| Time | Predicted vertical step (mm) | Average vertical velocity (m/s) | Predicted height (mm) | Teacher height (mm) |
|---:|---:|---:|---:|---:|
| 2.5 ms | −0.031029 | −0.012412 | 38.532783 | 38.532784 |
| 5 ms | −0.092320 | −0.036928 | 38.440463 | 38.440460 |
| 10 ms | −0.214904 | −0.085961 | 38.071947 | 38.071945 |
| 40 ms | −0.950402 | −0.380161 | 30.712363 | 30.712362 |

**Release through a column.** [Arrival.py](Arrival.py) takes each of the 108 upper grains per column scene, holds its state at frame zero and supplies only the lower grain's most recent displacement after a delay of one to four samples. The target retains the teacher's original clock. A scalar least-squares fit uses the same position and displacement weighting over 12 predicted steps. It adds `1.407456 × incoming` to the first step from rest. The first target displacement spans the missing motion from the initial position. At runtime [Arrival.hlsl](Arrival.hlsl) uses a confidence-weighted mean over eligible moving neighbours. The fit uses one sender. See [arrival.json](arrival.json).

**Lateral transfer.** For pulse windows, the fitting mask requires prior motion below 0.025 mm, mean neighbour motion above 0.012 mm and zero encoded surface travel. Least squares fits the horizontal target to `0.967638 × prior + 0.041788 × neighbour`. It penalizes step error plus 0.25 times the squared cumulative error at each prefix of the masked window. The teacher supplies the inputs each step, so this score measures prediction given an observed history. Runtime eligibility also depends on the decoder and uses the inherited [bed profile](../../13-EXAMM-10/Train/DEM/bed.json) thresholds of 0.024742 and 0.011073 mm. The latter reuses the surface threshold for adjacent motion.

## Support, packing and the high-message gate

- **Surface support.** For all families except Arc, an example is held if every displacement from the initial position over four samples stays below 0.095 mm. For upper column grains the label uses motion relative to the grain below. A floor or grain link must pass both a gap and upward-normal threshold. A grid search charges three times as much for false support as for false release. The fitted 0.010 mm and 0.45 cutoffs are at the search limits. The shader uses this strict rule for boundaries.
- **Grain support.** [Packing.py](Packing.py) computes separate link criteria from the last frames of settled DEM examples. It uses the second percentile of positive upward normals on pairs with gaps below 0.01 mm, then the 95th percentile of the corresponding gaps after position jitter of ±0.14 mm horizontally and ±0.08 mm vertically. [Packing.hlsl](Packing.hlsl) accepts a gap below 0.176807 mm and an upward normal component above 0.007090. Support is local. There is no full graph traversal to the floor.
- **Packing.** Sum `clamp(1.5 × (0.52 − gap_mm), 0, 1)` over neighbours. A sweep in increments of 0.125 minimizes missed free examples plus half the fraction of settled examples classified as free. The fitted sparse threshold is 3.125. Positive examples use initial Drop, Arc, Raft and Column states.
- **High pair messages.** Evaluate the inherited [pair network](../../13-EXAMM-10/Train/DEM/Edge.hlsl) on all 11,262 overlapping unordered pairs in the initial compressed training frames. Its input is centre distance divided by the sum of radii. The chosen 90th percentile yields `alert = 0.18715013`. In a visited neighbourhood the largest pair output above this threshold sends even a zero-motion recipient through both edge layers. This score is dimensionless. It is neither a force nor a measured pressure. The percentile and max pooling are design choices. [packing.json](packing.json) records the calibration.

## Runtime decisions and limitations

[Contacts.hlsl](../Contacts.hlsl) indexes all IDs every 400 Hz sample. Quiet grains may skip detailed evaluation. All grains are visited initially, then staggered groups are revisited at least once every 16 samples, or 40 ms. Local activity can trigger earlier inspection. A skipped grain does not evaluate the high-message gate that step.

1. For an inspected grain, gather nearby links within 0.52 mm and measure the tray and tool geometry. A neighbour previously on the free-group route can send motion instead of acting as stationary support.
2. A grain without positive support, with sparse packing and more than 4 mm clearance from the nearest boundary takes the free-group route. Otherwise the inherited activity checks decide whether to run the recurrent decoder. If its proposal is zero or skipped and support is absent, the shader uses the free-travel estimate through the bounded bed output function.
3. The lateral model can replace horizontal components of a nonzero ordinary proposal when the receiver qualifies and encoded surface travel is zero. Eligible grains then receive two exchanges using the same learned edge functions. [EXAMM11.cpp](../EXAMM11.cpp) rebuilds the graph at provisional positions for each exchange. Only the final result is published.

| Offline validation diagnostic | Result | Scope |
|---|---:|---|
| Flight position and velocity RMSE | 0.000150 mm and 0.00000247 m/s | 45,713 pre-impact grain steps |
| Delayed column position RMSE | 1.491 → 0.159 mm | 1,296 clips without and with the sender term |
| Lateral step RMSE | 0.01952 → 0.01307 mm | 21,667 masked steps, zero predictor versus fitted model |
| Strict support errors | 1 false support and 61 false releases | 2,160 labels before the runtime grain-link rule |
| Sparse classification | 100% free recall, 32.08% of settled grains marked sparse | 1,728 free and 1,440 settled examples before other gates |

These component scores omit runtime routing interactions, floating-point shader effects and long-term contact stability. Sparse classification alone would release many settled grains. The prescribed vertical axis, fixed cadence and synthetic delays limit generalization. The fit does not enforce conservation, constrain penetration or optimize GPU time. The [full-bed regression](../Air/README.md) separately examines support and motion on hardware.

## Reproduce the fit

Run from the Sift root with LLVM-MinGW clang++, Python 3.11 or newer and NumPy. Use a fresh scratch parent for the two sibling directories. If the original EXAMM - 10 DEM data and windows already exist, set `$base` to their parent and skip the first block after the path assignments. The inherited model files remain fixed throughout.

~~~powershell
$base = "Checks/Refit11"
$old = "$base/Examm10"
$work = "$base/Examm11"
$prior = "Approaches/13-EXAMM-10"
$src = "Approaches/14-EXAMM-11/Train"

New-Item -ItemType Directory -Force -Path $old | Out-Null
clang++.exe -std=c++20 -O3 -march=native -ffp-contract=off -static "$prior/Data/Generate.cpp" -o "$old/Generate.exe"
& "$old/Generate.exe" "$old/Data" 80 1000 4
clang++.exe -std=c++20 -O3 -static -shared "$prior/Evolution/Window.cpp" -o "$old/Window.dll"
python -B "$prior/Evolution/Samples.py" --data "$old/Data" --out "$old/Evolution/Samples" --dll "$old/Window.dll"
~~~

The next block regenerates the 120 cases and checks hashes before fitting. Use an empty or absent `Train/Data` path. The Python scripts overwrite the manifests, JSON reports and generated HLSL in this source folder. `Arrival.py` consumes `fit.json`. Run in a working copy if preserving the archived outputs.

~~~powershell
New-Item -ItemType Directory -Force -Path "$work/Train" | Out-Null
clang++.exe -std=c++20 -O3 -static '-Wl,--threads=1' "$src/Scenes.cpp" -o "$work/Train/Scenes.exe"
& "$work/Train/Scenes.exe" "$work/Train/Data"
foreach ($row in Import-Csv "$src/index.csv") {
    $path = "$work/Train/Data/$($row.input)/trajectory.bin"
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $row.sha256_trajectory) {
        throw "Trajectory hash mismatch for $($row.input)"
    }
}
python -B "$src/Fit.py" $work
python -B "$src/Packing.py" $work
python -B "$src/Arrival.py" $work
~~~

The offline fit needs no GPU. Compiler, floating-point and numerical library differences can affect reproducibility. For deployment on Windows, [Build-EXAMM11.ps1](../../../Tools/Build-EXAMM11.ps1) compiles the generated HLSL as part of the solver and requires the existing `02-Grain/Bed.bin` asset.
