# Full-bed validation

[Trial.cpp](Trial.cpp) uses the exported scene DLLs through the same native
interface as the player. Every run compares all 1,850,398 initial positions
and radii byte for byte with the Grain bed. The total is 8.357807 kg at
1,600 kg/m³. The 12-slat stroke matches `Studio.DriveCheck`. It rests for
18 frames, descends to frame 42, sweeps to 74, raises to 100, holds to
124, tips to 165 and ends at 184. Frame numbers start at one.

## Commands

Run from the project root with LLVM-MinGW on x64 Windows. Build the
individual solver DLLs and shaders first. Each output folder must be
new or empty.

```powershell
$src = 'Approaches/12-EXAMM-9/Check'
$assets = 'Assets/StreamingAssets/Approaches'
$work = 'Checks/Examm9/Bench'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -static -Wall -Wextra -municode '-Wl,--threads=1' "$src/Trial.cpp" -ld3d11 -ld3dcompiler_47 -o "$work/Trial.exe"
if ($LASTEXITCODE) { throw 'Trial build failed' }
& "$work/Trial.exe" $assets "$work/Software" denseCheck
if ($LASTEXITCODE) { throw 'Metric verification failed' }
& "$work/Trial.exe" $assets "$work/All" 3
if ($LASTEXITCODE) { throw 'Timed run failed' }
& "$work/Trial.exe" $assets "$work/MonitorGrain" denseGrain
if ($LASTEXITCODE) { throw 'Grain monitoring failed' }
& "$work/Trial.exe" $assets "$work/Monitor" dense
if ($LASTEXITCODE) { throw 'Monitoring failed' }
& "$work/Trial.exe" $assets "$work/MonitorGrain" denseGrain
if ($LASTEXITCODE) { throw 'Grain monitoring failed' }
python -B "$src/Timeline.py" $work
python -B "$src/TrialVerify.py" "$work/MonitorGrain/dense.csv"
python -B "$src/TrialVerify.py" "$work/Monitor/dense.csv"
```

## Timed runs

Modes `0`, `1` and `3` select EXAMM - 9 alone, one run of each GPU
solver or three runs of each. The starting index rotates by three per
repeat. Compact TRACE and the EXAMM graph solvers use their default local
substep settings. Learned options are enabled where the ABI provides them.

Each 1/60 s frame submits eight nominal ticks. EXAMM - 8 and EXAMM - 9
consume four ticks per learned transition. D3D11 timestamps enclose the
solver callback including its copy into the shared output. The host rejects
disjoint or nonpositive spans. `frames.csv` records milliseconds for every
frame. `summary.csv` records arithmetic means and nearest-rank p95 values
(rank 175 of 184). No frames are discarded. `host.csv` records the two
raw GPU timestamps, frequency, host time through submission and time
through query completion. These host intervals overlap GPU work and
cannot be subtracted as independent costs.

The GPU clock excludes scene creation, rendering and audit readback.
Readbacks and per-frame synchronization can affect scheduling or clocks,
so this is an isolated solver benchmark. No raw particle snapshots go to
disk. Seven full position arrays are retained in RAM on the first run,
at frames 1, 17, 42, 74, 101, 124 and 184. Repeats retain 74, 101 and
184. [Quality.cpp](Quality.cpp) evaluates them after each 184-frame
run with the independent [CPU pair grid](../../04-EXAMM-2/Dense3D/Geometry.cpp).
The detailed per-run CSVs and combined `quality.csv` preserve the
[earlier audit](../../11-EXAMM-8/Check/Quality.cpp) column definitions.
The 11-solver [chart generator](../../../Documentation/Media/AllSolvers/README.md)
expects all three repeats.

## Monitor every learned transition

Mode `dense` runs EXAMM - 9, EXAMM - 8 and compact TRACE at 368
common observation times each. Select one with `dense9`, `dense8` or
`denseTRACE`. Run `denseGrain` separately for Grain GPU. The host submits four nominal ticks to the frame midpoint
and four to its endpoint. Each submission covers 1/120 s and yields one
row in `dense.csv`. This samples every EXAMM - 9 and EXAMM - 8 transition.
Grain GPU and TRACE can have internal steps between observations. These runs are separate
from timing. Different command grouping, floating-point interpolation and
parallel neighbour order can change the trajectories.

[The monitor](TrialDense.h) binds the completed output read-only and builds
its own hash table using [two diagnostic kernels](TrialShader.h). Cells
are 3.2 mm wide. Each query spans its particle radius plus 1.55 mm, more
than the largest radius. Exact centre distances reject unrelated hash
collisions. The cell offsets within a query have distinct bucket indices.
Only the smaller ID owns the pair. The guarded distance test uses double
precision for squared comparisons and float32 for maximum depths. A
hardware double-precision shader is required. Only 44 bytes of counters
and maxima cross back per step except at the independent checks.

The CPU grid independently audits the seed and steps 148, 202 and 368.
Counters must match exactly. Tolerances are 0.01 µm for peak pair depth,
0.000002 for the relative depth and 0.1 µm for peak tray intrusion.
Nonfinite or extreme coordinates, radius mismatches, counter overflow or
failed comparisons invalidate the run. The software-only `denseCheck`
fixture deliberately changes seven seed positions. It produced 3,883,983
overlapping pairs, one severe pair, four tray intrusions and six elevated
centres in both WARP and the independent CPU calculation.

## Interpretation

- A severe pair has centre separation strictly below half the sum of its
  radii. Maximum absolute penetration and maximum penetration divided by
  summed radii can belong to different pairs.
- Tray counts include spheres penetrating the floor or rounded side by
  more than 1 µm. The union counts a grain once. This measures penetration
  into the tray, separately from scoop contact.
- Lift counts centres above 75 mm, including airborne grains. Held mass
  in the snapshot table tracks elevated IDs from the largest sampled lift
  so far. The previous-state fields compare consecutive saved checkpoints.
- Always report solver time separately from containment, overlap and
  measured lift. The compact TRACE DLL is a local comparator. The
  published Sand benchmarks address a different dataset and protocol.
