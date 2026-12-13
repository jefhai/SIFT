# Full-bed validation for EXAMM - 10

[Trial.cpp](Trial.cpp) opens the same DLLs and shaders as the Windows
player. The four primary solvers are Grain GPU, compact TRACE, EXAMM - 9
and EXAMM - 10 DEM. Every trial compares the initial positions and
radii of all 1,850,398 grains byte for byte with the Grain bed. Total
mass at 1,600 kg/m³ is 8.357807 kg. Each new scene starts with an empty
recurrent history and the same 12-slat scoop.

## What the dense checks found

![Severe pair counts and elevated grains at matched instants](../Results/Stroke.svg)

[Matched peaks](../Results/peaks.csv) · [All four traces](../Results/dense.csv) · [Every EXAMM - 10 transition](../Results/native.csv) · [Separate timed comparison](../../../Documentation/Media/Solvers10/README.md)

At 122 matched instants, EXAMM - 10 peaked at **1,230 severe pairs**
against 7,729 for EXAMM - 9 and 237 for compact TRACE. EXAMM - 10
reduced the peak relative to its predecessor, but it still had severe
overlap at 104 of 122 instants. Compact TRACE had severe overlap at
13 instants despite showing zero at the three main timed checkpoints.

| Solver | Peak pairs at 122 matched times | Peak across all 368 requests | Worst fractional overlap across 368 requests | Pairs at last request |
| --- | ---: | ---: | ---: | ---: |
| Grain GPU | 310,296 | 310,296 | 100.00% | 4 |
| Compact TRACE | 237 | 237 | 74.27% | 0 |
| EXAMM - 9 | 7,729 | 7,783 | 98.91% | 5 |
| EXAMM - 10 DEM | 1,230 | 1,230 | 93.11% | 45 |

The last request is frame 184. The last point on the matched curves
is frame 183. The rightmost column therefore covers one extra frame.
Peak counts and worst fractional overlap can occur at different times.

The independent 400 Hz EXAMM - 10 run peaked at 1,272 severe pairs
at transition 502 (1.255 s). Its worst fractional overlap was 91.98%
at transition 590. Severe overlap occurred in 1,041 of 1,226 transitions.
The final count was 53 pairs. **No tray intrusion exceeded 1 µm** in
either monitoring pass. Good containment can coexist with substantial
grain compression. The two passes used different input grouping and
fresh simulations, so differences between their peaks cannot be
attributed to sampling frequency alone.

## Reproduce

Run from the SIFT project root with LLVM-MinGW on x64 Windows. Build
the native solver assets first. Each capture needs its own new or empty
directory. The commands below reproduce the twelve-solver comparison,
the three training variants and the two separate monitors. For a
shorter comparison, replace mode `3` with `focus3`.

~~~powershell
$src = 'Approaches/13-EXAMM-10/Check'
$assets = 'Assets/StreamingAssets/Approaches'
$work = 'Checks/Examm10/Bench'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -static -Wall -Wextra -municode '-Wl,--threads=1' "$src/Trial.cpp" -ld3d11 -ld3dcompiler_47 -o "$work/Trial.exe"
if ($LASTEXITCODE) { throw 'Trial build failed' }
& "$work/Trial.exe" $assets "$work/Software" denseCheck
if ($LASTEXITCODE) { throw 'Software fixture failed' }
& "$work/Trial.exe" $assets "$work/All" 3
if ($LASTEXITCODE) { throw 'Timed run failed' }
python -B Documentation/Media/Solvers10/Plot.py "$work/All"
if ($LASTEXITCODE) { throw 'Clock validation failed' }
python -B Documentation/Media/Solvers10/StrokeTime.py "$work/All"
if ($LASTEXITCODE) { throw 'Stage timing failed' }
& "$work/Trial.exe" $assets "$work/Models" variants3
if ($LASTEXITCODE) { throw 'Variant capture failed' }
python -B Documentation/Media/Solvers10/Plot.py "$work/Models"
if ($LASTEXITCODE) { throw 'Variant clock validation failed' }
& "$work/Trial.exe" $assets "$work/Monitor" dense
if ($LASTEXITCODE) { throw 'Monitoring failed' }
python -B "$src/Timeline.py" "$work/Monitor"
if ($LASTEXITCODE) { throw 'Monitoring validation failed' }
& "$work/Trial.exe" $assets "$work/Native" denseNative10
if ($LASTEXITCODE) { throw 'Native monitoring failed' }
python -B "$src/TrialVerify.py" "$work/Native/dense.csv"
if ($LASTEXITCODE) { throw 'Native clock validation failed' }
~~~

| Trial mode | What it measures |
| --- | --- |
| `0` | One timed stroke with EXAMM - 10 DEM |
| `focus1` or `focus3` | Four primary solvers, one or three repeats |
| `1` or `3` | All twelve full-bed GPU solvers, one or three repeats |
| `variants` or `variants3` | EXAMM - 10 Hybrid, DEM and MPM via `OpenVariant`, one or three repeats |
| `dense` | A separate stroke for each primary solver sampled every four input ticks |
| `denseGrain`, `denseTRACE`, `dense9`, `dense10` | One of the four monitors |
| `denseNative10` | Every completed EXAMM - 10 transition |
| `denseCheck` | Software-only WARP fixture and independent CPU comparison |

## Prescribed stroke and time

The [interactive controller](../../../Assets/Scripts/Studio.cs) supplies
the same `DriveCheck` pose sequence. Numbered from one, frames 1–18
hold the scoop still. It descends through frame 42, sweeps through 74,
lifts to 100, holds to 124 and tips through 165. The final frame is 184.

Each timed frame requests eight nominal ticks of 1/480 s in one callback.
EXAMM - 9 and EXAMM - 8 complete two 120 Hz transitions per frame.
EXAMM - 10 advances at 400 Hz, storing the remaining fraction between
calls. After `n` input ticks its completed count is `floor(5n/6)`.
A new world must begin at zero. The harness calls `Samples` outside
timing and rejects any count discrepancy. EXAMM - 10 consequently
executes 6, 7 and 7 transitions over each three-frame cycle. Over 184
frames the solver completes 1,226 transitions and retains 2/3 of a
transition. The last output therefore lags the requested time by
1.667 ms. No extra step is inserted. Frames 74 and 101 have 493 and
673 completed transitions, each 0.833 ms behind the command.

## Timed capture

Each repeat rotates the first solver by three slots or one slot for
training variants. The check uses default local refinements and enables
learned contacts for optional graph controls. The host records raw D3D11
timestamps around the native callback, including the copy to the shared
particle buffer. Disjoint or nonpositive intervals invalidate a capture.
Scene initialization, rendering, particle readback and geometry audits
are excluded. Per-frame synchronization and occasional readback can
still affect scheduling and clocks.

The standard export `Open` selects DEM. The
[scene settings](../../../Assets/Scripts/Interface.cs) and
`variants3` use `OpenVariant` with model IDs 0 for Hybrid, 1 for DEM
and 2 for MPM. These are three neural networks trained with different
data. The live solver executes the selected model. No reference DEM
or MPM trajectory is replayed. The [full-bed implementation](../BedContacts.hlsl)
uses thresholds and an output scale derived from training examples by
[Bed.py](../Train/Bed.py). The offline Sand transfer test uses a different
output stage. Timing and error measurements from these studies answer
different questions.

- `frames.csv` contains every GPU duration, the run order and cumulative
  EXAMM - 10 samples. A zero in that last field marks another solver.
- `host.csv` retains clock frequency, raw GPU ticks, CPU submission time
  and host time through synchronization. The latter two overlap GPU work.
- `summary.csv` reports means and nearest-rank p95 at rank 175 of 184.
  [Plot.py](../../../Documentation/Media/Solvers10/Plot.py) independently
  validates the clocks and reconstructs these statistics from three repeats.
- `quality.csv` records full-bed checkpoints from the timed run. Frames
  1, 17, 42, 74, 101, 124 and 184 are retained for the first repeat.
  Later repeats keep frames 74, 101 and 184. The host stores snapshots
  in RAM and processes them after each run with the same
  [CPU audit](../../12-EXAMM-9/Check/Quality.cpp) as EXAMM - 9.

Seven snapshots use about 198 MiB of RAM at peak in addition to the
bed, readback buffers, analysis grid and solver. The complete 36-stroke
capture writes CSV measurements only. The two diagnostic modes also
write only counters and maxima. The separate
[pulse study](../Shake/Transmission.md) stores compact traces for
matching IDs across runs.

## Separate dense monitoring

[TrialDense.h](TrialDense.h) binds each completed output read-only.
The [audit kernels](../../12-EXAMM-9/Check/TrialShader.h) build an
independent 3.2 mm spatial hash. A query spans each particle radius
plus 1.55 mm. Exact squared distances in double precision reject
unrelated hash collisions. Each pair is owned by the smaller ID.
Hardware double-precision shader support is required. Except at the
independent checks, only 44 bytes of counters and maxima are read back.

The default monitor interpolates to the halfway and end pose of each
frame, submitting four ticks each time. This gives 368 rows per solver.
`input_tick` and `t_seconds` are command time. `state_seconds` is the
actual completed state time. [Timeline.py](Timeline.py) compares only
every third row, when all clocks coincide, leaving 122 observations at
40 Hz through frame 183. It archives all rows, including those between
aligned samples. A maximum on the aligned curve may miss larger peaks.

The native monitor requests one tick at a time and audits every newly
completed 400 Hz transition. It skips repeated output buffers. Its
1,226 observations form a separate diagnostic. Changing command grouping,
interpolation rounding or neighbour ordering can affect trajectories
relative to the timed run.

The CPU grid checks the initial bed and rows 148, 202 and 368 in the
regular monitor. The native monitor uses transitions 493, 673 and 1,226.
Counts must agree exactly. The maximum may differ by 0.01 µm in absolute
pair penetration, 0.000002 in the relative fraction or 0.1 µm in tray
intrusion. Invalid positions, radius mismatches and counter overflow
invalidate the run. [TrialVerify.py](TrialVerify.py) checks the recorded
time sequence and audit flags. The WARP fixture with seven deliberately
changed grains produced 3,883,983 overlapping pairs, one severe pair,
four tray intrusions and six elevated centres in both implementations.

## Interpretation and player checks

A severe overlap means centre distance strictly below half the sum of
two radii. Peak penetration and peak relative penetration may refer to
different pairs. A tray intrusion means floor or rounded side penetration
over 1 µm. Each grain counts once in the union. Lift counts centres
above 75 mm, including those in free flight. Held mass follows IDs from
the highest sampled lift so far. These checks cannot determine material
accuracy. Compact TRACE is the local DLL. The published Sand tests use
a different dataset and protocol.

Use `node Approaches/13-EXAMM-10/Check/Player.cjs PLAYER_LOG` on a
completed `-sift-check` run. It verifies 13 full scene cycles, 11 reloads
and seven EXAMM - 10 measurements including lift and fresh resets. F3
opens DEM. Selecting Hybrid or MPM in Settings creates a fresh world
and preserves the slat count and camera. The `variants` mode independently
opens all three models and verifies identical starting beds and clocks.
