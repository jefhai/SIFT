# All ten particle solvers on one stroke

![Time, lift and severe overlap for all eight EXAMM scenes, Grain GPU and compact TRACE](Comparison.svg)

[Per-run results](runs.csv) · [Averages](means.csv) · [Raw frame times](frames.csv) · [Run order](summary.csv) · [All 130 snapshot audits](quality.csv)

## How to read the comparison

Each Windows DLL starts with the identical 1,850,398-grain, 8.357807 kg bed. The 12-slat scoop waits, descends, sweeps, lifts, holds and tips on the same 184-frame path. Each frame advances 1/60 s of simulated time. EXAMM - 8 applies two learned 1/120 s transitions. Other scenes use eight 1/480 s ticks with their default local refinements where available. The host enables the learned options. The original EXAMM predicts scoop occupancy to schedule work. Later scenes learn different quantities. See the [scene archive](../../../README.md#scene-archive) for the differences. Talus has a different CPU bed representation and is outside this comparison.

- **GPU time** comes from D3D11 timestamps around the queued DLL step, including the output copy. Timing excludes loading, readback for the audit, Unity rendering and offline training. It includes the solver's chosen scheduling. This measures the full solver, not isolated neural inference. Each bar is the average of three 184-frame run means on one RTX 5070 Ti. The starting slot rotates by three between runs. The p95 column in means.csv averages the three within-run 95th percentiles.
- **Lift** counts grain centres above 75 mm at frame 101. Airborne grains count too. A larger count does not establish higher accuracy.
- **Severe overlap** counts unordered grain pairs whose centres are closer than half the sum of their radii. We check the end of the dig at frame 74 and after tipping at frame 184. The chart rounds mean counts and marks nonzero means below one as &lt;1. A displayed zero means zero measured events at these sampled frames.
- **Tray intrusion** counts grains penetrating the floor or rounded side by more than 1 µm. EXAMM - 8 averaged 9,370 at frame 184. The other scenes averaged zero there. The CSV includes the largest depth and measures all overlapping pairs separately from severe ones.

EXAMM - 8 used about 75% less GPU time than Grain GPU and 88% less than compact TRACE. This falls short of an overall physics win. It had fewer severe overlaps than Grain during digging but retained thousands after the tip. Compact TRACE had at most one severe overlap at the sampled dig. The same stroke was used for development. Repeats measure variance from execution order, clocks and other machine activity. Different paths, slat counts, beds, GPUs and physical samples require independent tests. The [earlier three-scene study](../Timing.md) used a separate run.

## Reproduce

From the Sift root, use x64 LLVM-MinGW, Python 3 and a D3D11 adapter. The trial requires a fresh output directory and about 4 GB of space. The default invocation of Plot.py uses the checked-in CSVs. Passing a trial directory imports new measurements and replaces the comparison files.

```powershell
$src = 'Approaches/11-EXAMM-8/Check'
$work = 'Checks/Examm8'
$out = "$work/All"
$assets = 'Assets/StreamingAssets/Approaches'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -O3 -std=c++17 -static -municode "$src/Trial.cpp" -ld3d11 -o "$work/Trial.exe"
clang++.exe -O3 -std=c++17 -static "$src/Quality.cpp" -o "$work/Quality.exe"
& "$work/Trial.exe" $assets $out 3
if ($LASTEXITCODE) { throw 'Trial failed' }
foreach ($row in (Import-Csv "$out/summary.csv")) {
    $dir = "$out/$($row.model)-$($row.repeat)"
    & "$work/Quality.exe" "$assets/02-Grain/Bed.bin" $dir | Set-Content "$dir.csv" -Encoding ascii
    if ($LASTEXITCODE) { throw 'Snapshot audit failed' }
}
python Documentation/Media/Solvers/Plot.py $out
```

[Trial.cpp](../../../Approaches/11-EXAMM-8/Check/Trial.cpp) verifies the initial bed and checks the radius and finite coordinates of every ID at seven points on each run. It saves all seven on the first run and three on later runs. [Quality.cpp](../../../Approaches/11-EXAMM-8/Check/Quality.cpp) checks the saved snapshots independently. [Plot.py](Plot.py) checks complete case coverage and recomputes the timings from all 5,520 frames.
