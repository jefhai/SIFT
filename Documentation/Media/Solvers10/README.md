# Solver timing and contact quality

**EXAMM - 10 DEM used 45.73% less GPU time per frame than compact
TRACE** on the full scoop stroke. Most of the saving came after lift.
The p95 reduction was smaller at 18.34%. The models produced different
lift and overlap counts, so the time reduction alone cannot establish
equal physical accuracy.

![Mean GPU time, lifted grains and geometric errors on one stroke](Comparison.svg)

[Means](means.csv) · [Individual runs](runs.csv) · [GPU times](frames.csv) · [Order and p95](summary.csv) · [Snapshot measurements](quality.csv) · [Raw clocks](host.csv)

## When time was saved

![Seven phases of the stroke with the observed range of mean GPU times](StrokeTime.svg)

The [stage measurements](phases.csv) show two distinct periods. Across
the first 100 frames through the end of lift, EXAMM - 10 took 17.53 ms
per frame against compact TRACE's 22.28 ms, a **21.33% reduction**.
Over the remaining 84 frames it took 8.58 ms against 27.73 ms, a
**69.07% reduction**. These later frames accounted for 77.2% of the
total GPU time saved. The 30% time target is met on average over this
local stroke. The published TRACE Sand tests require a separate comparison.

The sweep itself took 26.07 ms for EXAMM - 10 and 14.88 ms for
EXAMM - 9. Despite the higher sweep cost, EXAMM - 10 averaged 9.43%
less GPU time over the whole stroke. Its p95 frame time rose from
20.03 to 29.37 ms. The [pulse experiment](../../../Approaches/13-EXAMM-10/Shake/Transmission.md)
also found that many interior grains had zero signed response.
These results leave open how much time is saved by suppressing motion
that a physical bed would transmit.

| Solver | Mean GPU ms | Range of run means (ms) | GPU p95 (ms) | Host through synchronization (ms) |
| --- | ---: | ---: | ---: | ---: |
| Grain GPU | 11.94 | 11.85–12.03 | 25.73 | 14.51 |
| Compact TRACE | 24.77 | 24.53–25.17 | 35.97 | 26.88 |
| EXAMM - 9 | 14.84 | 14.59–15.18 | 20.03 | 20.70 |
| EXAMM - 10 DEM | 13.44 | 13.24–13.62 | 29.37 | 17.90 |

Including host submission and synchronization gives a 33.39% reduction
against compact TRACE. Those intervals are more variable. EXAMM - 10
run means ranged from 13.38 to 20.41 ms and compact TRACE from 24.74
to 31.16 ms. All comparisons use an NVIDIA GeForce RTX 5070 Ti.

At the dig checkpoint, EXAMM - 10 had 1,105–1,127 severe overlaps,
compared with 7,071–7,296 for EXAMM - 9 and zero for compact TRACE.
EXAMM - 10 averaged 19,175 centres above 75 mm at lift, compared
with 8,578 for compact TRACE. After tipping, 987–1,033 centres were
still above that height for EXAMM - 10 and none for compact TRACE.
The EXAMM - 10 severe overlap count at lift stayed the same at the
final checkpoint in each run. The counts alone cannot identify whether
the same pairs remained compressed.

## Reading the comparison

The chart compares the DLLs on the same 1,850,398-grain bed with the
same 12-slat scoop. The controller prescribes 184 frames of motion at
60 simulated frames per second. Each row averages three fresh runs.
The starting solver rotates by three positions on each repeat. The
[benchmark](../../../Approaches/13-EXAMM-10/Check/Methods.md) documents
the command sequence and the independent geometry checks.

- **GPU time** covers the native solver callback and its output copy.
  The clock excludes rendering and audit readback. The p95 column
  averages the three within-run 95th percentiles. Submission and
  synchronization times are recorded separately and overlap GPU work.
- **Lift** counts grain centres above 75 mm at frame 101. Airborne
  grains count. This measurement has no prescribed target.
- **Severe overlaps** count pairs closer than half the sum of their
  radii, once per pair. Dig and after-tip checkpoints are frames 74
  and 184. The final column counts grains penetrating the rounded tray
  side or floor by more than 1 µm after tipping.
- A zero at a checkpoint can miss larger peaks between measurements.
  The separate [monitor](../../../Approaches/13-EXAMM-10/Check/Methods.md#separate-dense-monitoring)
  compares the four primary solvers at exactly matched times. Neither
  this stroke nor the monitoring pass measures against physical litter.

All solvers receive eight 480 Hz ticks per timed frame. EXAMM - 10
defaults to the DEM network. It performs 400 learned transitions per
simulated second, alternating six or seven per frame as the fractional
clock advances. During 184 frames it completes 1,226 transitions.
At the three checkpoints its state trails the command by 0.833, 0.833
and 1.667 ms respectively. EXAMM - 8 and EXAMM - 9 update at 120 Hz.
Other solvers use the nominal ticks plus their default local refinements.
These times describe whole solvers at their respective settings.
Compact TRACE is the local comparator. The published Sand protocol
uses a different model and dataset.

## How the three training variants behaved

![Separate 400 Hz runs with Hybrid, DEM and MPM training data](Variants/Comparison.svg)

[Individual variant runs](Variants/runs.csv) · [Full-bed checkpoints](Variants/quality.csv) · [Timing records](Variants/frames.csv)

Each variant ran three times in a separate, rotated comparison on the
NVIDIA GeForce RTX 5070 Ti. The ranges below span the three run means.
They show repeatability on this stroke. They do not describe uncertainty
across different beds or motions.

| Training variant | Mean GPU ms | Range of means (ms) | Lift at frame 101 | Above 75 mm after tipping | Severe pairs after tipping |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hybrid | 122.29 | 121.39–122.79 | 3,650 | 246 | 168 |
| DEM | 13.78 | 13.40–14.07 | 19,147 | 964 | 39 |
| MPM | 38.78 | 38.11–39.26 | 33,211 | 180,932 | 810,146 |

**DEM was fastest and had the fewest severe overlaps after tipping.**
It still averaged 1,107 severe overlaps during the dig, compared with
592 for Hybrid. Hybrid's mean grain height fell from 25.32 to 20.45 mm.
The high MPM lift count is misleading. By the final frame the number
above 75 mm had grown more than fivefold since lift and more than
809,000 pairs overlapped severely in every run. This is a sign of
instability. None of the three variants recorded a tray intrusion
above 1 µm at the final checkpoint.

The [training variants](../../../Approaches/13-EXAMM-10/Train/README.md)
use different recurrent graphs, fitted weights and activation thresholds.
Their names identify the trajectory data. The comparison cannot isolate
the effect of the data source alone. The default DEM row above and the
DEM result in the main solver chart come from separate captures.

## Reproduce

Use `Trial.exe` mode `3` for all twelve full-bed GPU solvers or `focus3`
for Grain GPU, compact TRACE, EXAMM - 9 and EXAMM - 10. Talus uses a
different CPU representation. Both modes write the same table formats.
To preserve one capture when processing another, pass `--out FOLDER`.

From the project root, point the standard-library Python generator to
the completed trial folder. The command below assumes mode `3` wrote
to `All`. Use the corresponding folder if running `focus3`.

~~~powershell
python -B Documentation/Media/Solvers10/Plot.py Checks/Examm10/Bench/All
python -B Documentation/Media/Solvers10/StrokeTime.py Checks/Examm10/Bench/All
python -B Documentation/Media/Solvers10/Plot.py Checks/Examm10/Bench/Models
~~~

Mode `variants3` compares the Hybrid, DEM and MPM networks inside
EXAMM - 10. The example assumes this capture is in `Models`. It
rotates the starting model by one slot per run. Its
capture goes into the `Variants` subfolder when plotted with the
default output setting. Regeneration without arguments uses the main
archived comparison.

The [generator](Plot.py) recomputes every GPU interval from raw ticks,
checks the EXAMM - 10 sample counts and run order, reconstructs mean
and nearest-rank p95 and validates all snapshot counts. The twelve-solver
capture contains 36 runs, 6,624 GPU intervals and 156 full-bed snapshots.
The four-solver capture has 12 runs, 2,208 intervals and 52 snapshots.
The [stage timing script](StrokeTime.py) also checks that summing
the seven phases recovers the full stroke duration for each solver.
It uses the archived comparison when no path is supplied.
The [earlier eleven-solver study](../AllSolvers/README.md) is a separate
capture. Comparisons within a run series reduce differences in driver,
clock and background conditions.
