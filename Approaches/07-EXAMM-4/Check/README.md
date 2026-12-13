# EXAMM - 4 full-bed check

Run this command from the Sift root in PowerShell, with the x64 LLVM-MinGW compiler on PATH. Choose a fresh output directory. The check opens the installed scene DLLs and assets read-only and needs a hardware D3D11 device. Close competing GPU workloads before collecting timings.

```powershell
./Approaches/07-EXAMM-4/Check/Run.ps1 -Results ./Checks/lift-04-07
```

Use `-Compiler` for a full path to clang++.exe, `-Assets` for an alternative StreamingAssets/Approaches directory, or `-BaselineOnly` to check the 04 setup before 07 is built. The executable goes under the ignored local `.build` directory. Only the two CSV files go in the results directory.

## TRACE target

Use the following commands from the project root to reproduce the paired comparison on the installed simulation files. [Target.cjs](Target.cjs) accepts two or more directories in alternating order. Running it without arguments summarizes [target1](target1/summary.csv) and [target2](target2/summary.csv). The script verifies frame totals, trial counts, active TRACE substeps, contact activity, grain counts and cache overflow before computing the [scorecard](target.csv).

```powershell
$bench = './Approaches/07-EXAMM-4/Check'
$assets = './Play/Sift_Data/StreamingAssets/Approaches'
& "$bench/Run.ps1" -Trace -Assets $assets -Results ./Checks/TraceForward
& "$bench/Run.ps1" -Trace -Reverse -Assets $assets -Results ./Checks/TraceReverse
node "$bench/Target.cjs" ./Checks/TraceForward ./Checks/TraceReverse
```

TRACE runs its default Auto substep policy. The trials share initial bytes, particle count, physical time, stroke, slats, observation frames and GPU timer boundaries. Both scene DLLs are used unchanged with their own boundary rules and integration policies. The [local TRACE implementation](../../05-TRACE/README.md) is compact. It differs from the authors' full-width model and checkpoint.

The working target is 30% lower mean GPU time separately on **each** path. A second check rejects regressions in dig p99 overlap, severe-pair count or end p99 overlap. Lift count and hold motion help diagnose differences in outcome. These measurements alone cannot establish accuracy against a physical bed. See the [EXAMM - 5 plan](../../../Documentation/EXAMM-5.md) for the remaining tests.

## Protocol

[Check.cpp](Check.cpp) reuses the [headless DLL driver](../../05-TRACE/Benchmark/Bench.cpp) and [independent overlap scanner](../../04-EXAMM-2/Dense3D/Geometry.cpp). Every trial opens a fresh scene, reads back all 1,850,398 initial records and compares them byte-for-byte with 04's Bed.bin. Total mass uses sphere volumes at 1,600 kg/m³. Every frame checks finite positions, identical radii by index, successful timed submission and controller sampling. A trial needs contact evaluations, reused history and lift activity. Overflow emits a warning and stays in the results.

The straight dig uses 12 slats and the turning dig uses 7. Both follow the archived benchmark through the dig and use the [stationary scoop test](../../../Research/ScoopWalls/Hold.cpp) release adjustment during lift. At frame 100 the scoop reaches 126 mm with pitch −0.11 radians. The pose remains fixed for 120 more frames. Each frame advances eight 1/480 s steps. Run order reverses on the second path.

## Interpretation

- **GPU time** covers the scene callback including its output copy. D3D11 timestamps exclude Unity, rendering, the zero-step telemetry flush, diagnostic readbacks and CPU geometry checks. One trial per configuration gives a sample of performance on this packing.
- **frames.csv** records per-frame GPU time and directed contact counts. Passes and waits are cumulative. **summary.csv** totals the contact counts and divides total retained histories by total evaluations for reuse percentage. Particle counts above 75 mm include grains in flight. Zone mass is the controller's own occupancy estimate.
- **Hold motion** compares frames 160 and 220, the final second. Hold RMS covers all centers. The mid cohort contains every ID above 75 mm at frame 160, including any that fall afterward. Its RMS displacement and signed mean vertical change are blank if the cohort is empty. The retained count uses the same IDs at both endpoints. These measurements include normal sifting and cannot establish wall creep alone.
- **Overlap** measures unique sphere pairs after projection at frames 74 and 220. Mean and nearest-rank p99 use only overlapping pairs, in micrometers. The severe count uses penetration greater than half the sum of the radii. These are geometry checks at two instants. No physical calibration follows from the measurements.

## Single-grain GPU checks

From the Sift root, run these separately from the timing benchmark.

```powershell
New-Item -ItemType Directory -Force ./Checks | Out-Null
clang++.exe -std=c++17 -O3 -static -Wall -Wextra ./Approaches/07-EXAMM-4/Check/Probes.cpp -ld3d11 -o ./Checks/EX4-Probes.exe
if($LASTEXITCODE){throw 'Probe compilation failed'}
./Checks/EX4-Probes.exe ./Assets/StreamingAssets/Approaches/07-EXAMM-4
if($LASTEXITCODE){throw 'GPU probe failed'}
```

[Probes.cpp](Probes.cpp) uses the [single-sphere fixture](../../../Research/ScoopWalls/Single.cpp) with storage for both 07 spin banks. It dispatches the packaged Predict and Solve kernels. After 16 ticks on the rail, it samples displacement every half second for 2.5 s. Four static holds must stay within 0.01 mm in each measured direction. At +0.21 rad the grain must travel forward and drop over 50 mm.

The [recorded run](Probes.txt) showed zero vertical creep at all four holding pitches. At +0.21 rad the grain fell 58.09 mm in the first half second. With the scoop clear, gravity and the 0.9997 velocity multiplier gave an effective first-tick acceleration of −9.803709 m/s² with zero lateral acceleration. These probes isolate the scoop and gravity response. They do not exercise grain-to-grain contacts.
