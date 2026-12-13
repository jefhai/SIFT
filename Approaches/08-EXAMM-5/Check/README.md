# Comparing EXAMM - 5 with TRACE

[Native benchmark](Check.cpp) · [Scorecard](Score.cjs) · [Gravity and rail checks](Probes.cpp) · [Research criteria](../../../Documentation/EXAMM-5.md)

[Measured report](../Results/GPU/Report.html) · [Scorecard](../Results/GPU/scorecard.csv) · [Decision](../Results/GPU/decision.json) · [Interpretation](../Results/README.md)

## Offline checks

Run from the Sift root using Windows x64 LLVM-MinGW and Node.js 18 or newer. The first command compiles both C++ hosts, validates the CPU overlap scanner against exhaustive pair enumeration, checks the trial order and runs [synthetic scoring tests](Test.cjs). It creates no graphics device. The synthetic numbers stay in memory and never appear in the results. Use `-Compiler` for a full path to clang++.exe or `-Build` for a scratch build directory.

```powershell
$bench='./Approaches/08-EXAMM-5/Check'
& "$bench/Run.ps1" -CompileOnly
```

## Hardware runs

Reserve GPU time before choosing any of the following commands. Close competing GPU workloads. Each command requires a fresh results directory. By default, the driver uses the DLLs in Assets/StreamingAssets/Approaches. These examples select the installed simulator. The tests run offscreen, with no Unity editor or standalone application.

```powershell
$bench='./Approaches/08-EXAMM-5/Check'
$assets='./Play/Sift_Data/StreamingAssets/Approaches'
& "$bench/Run.ps1" -Assets $assets -Results ./Checks/EX5-smoke -Smoke -Probes
& "$bench/Run.ps1" -Assets $assets -Results ./Checks/EX5-screen -Repeats 2 -Profile
& "$bench/Run.ps1" -Assets $assets -Results ./Checks/EX5-timing -Repeats 12 -Probes
node "$bench/Score.cjs" ./Checks/EX5-timing
node "$bench/Report.cjs" ./Checks/EX5-timing
```

- **Smoke** exercises EXAMM - 5 once on the straight path. Review the output, telemetry and overflow before longer tests. This run cannot produce a comparative score.
- **Screen** runs 30 trials, two repeats of five solvers on each of three paths. This is the default. It reports averages, with insufficient evidence for a timing pass.
- **Timing** runs 180 trials. Six balanced blocks are the minimum needed by the median confidence test. More repeats can improve precision. Use an even count from 2 to 40. A trial-order check rejects partial or reordered data.
- **Probes** dispatches the installed 08 Predict and Solve kernels on a single awake sphere using the [archived fixture](../../../Research/ScoopWalls/Single.cpp). Free flight must have zero lateral acceleration and the expected first-tick vertical velocity after drag. Once settled on the rail, four stationary poses must stay within 0.01 mm for 2.5 seconds. A pitch of +0.21 radians must send the grain down by at least 50 mm. Results go to `probes.txt`. This test exercises gravity and boundaries without a second grain.
- **Profile** runs nine additional trials after all timed trials. It requests native per-kernel timestamps for EXAMM - 5 and its two controls. See `profile.csv` for mean milliseconds per valid frame. The groups are grid clear and prediction, the fused solve, local extra passes, observation, and output copy. Compare full and analytical solves with care. Different trajectories change contact counts. This difference cannot isolate neural instruction cost. Hardware memory-traffic counters and individual operations inside the fused solve remain unmeasured.

The runner creates a standalone Report.html after scoring. Select a path or repeat and click the solver names to change the lines displayed. The GPU and height charts share the frame cursor. The same raw measurements can be checked and the report regenerated offline with the last two commands.

## Standalone validation

Run the Windows build separately, outside any timed trials. This captures all scenes, including reset and reload. Use a fresh output folder.

```powershell
$dir=(New-Item -Type Directory ./Checks/Player08).FullName
$shots=(New-Item -Type Directory "$dir/screens").FullName
$log="$dir/player.log"
$player=Start-Process -FilePath ./Play/Sift.exe -WindowStyle Hidden -PassThru -Wait -ArgumentList @(
    '-force-d3d11','-sift-check',('"{0}"' -f $shots),'-logFile',('"{0}"' -f $log))
if($player.ExitCode){throw 'Player failed'}
node ./Approaches/08-EXAMM-5/Check/Player.cjs $log
```

[Player.cjs](Player.cjs) verifies eight cycles, six fresh reloads, full grain count and mass in 08, a successful lift, no dropped observations or contact history overflow, and fresh state after reset and reload. It checks mean height at all six instrumented checkpoints. The frame driver and score reader independently reject a bed averaging 20 mm or less at any measured frame. This threshold detects a catastrophic change from the initial 25.32 mm. It is specific to this box, fill and sequence. The mean weights every grain equally. It can hide localized compaction, so pairwise overlap scans remain essential.

## Matched simulations

Every trial opens a new world. The driver reads back the entire initial bed and requires byte identity with EXAMM - 5 Bed.bin. It checks all 1,850,398 IDs, radii, finite positions and spatial bounds every frame. The expected dry mass is 8.357807 kg. Each of the 220 frames advances 8 nominal steps of 1/480 s. Local extra passes subdivide the interval. All arms receive the same pose sequence.

| Arm | Configuration |
|---|---|
| TRACE-Auto | Installed [compact TRACE](../../05-TRACE/README.md) with automatic substeps |
| EXAMM4 | Installed [EXAMM - 4](../../07-EXAMM-4/README.md) with its prior controller |
| EXAMM5 | Learned correction and automatic local substeps |
| Analytic | Same 08 DLL, learned correction disabled and local substeps enabled |
| Unsplit | Same 08 DLL, learned correction enabled and local substeps disabled |

The first two strokes match [the previous paired trials](../../07-EXAMM-4/Check/README.md). They use a straight dig at 12 slats and a turning dig at 7 slats. A new 17-slat return arc moves the scoop from the far side with a curved lateral sweep. The path index rotates the first solver. Repeat two reverses repeat one, then the next pair starts one solver later. This balances early and late slots. All trials still use a single packing. New strokes increase coverage, without testing transfer to new beds.

`device.txt` identifies the graphics adapter. `assets.csv` records SHA-256 hashes for the packaged binaries. A second hash check rejects edits during measurement. `strokes.csv` stores the actual poses and slat counts. `frames.csv` includes per-frame GPU times, lift counts, sensed mass and directed contact counters. Pass and wait counters are cumulative. `summary.csv` includes trial timings, overlap measurements and hold motion.

GPU timestamps surround the public eight-step callback and output copy. Scene creation, diagnostic readbacks, the zero-step telemetry flush, independent CPU geometry scans and rendering are outside this interval. Simulated seconds per GPU second is 1000 / (60 × mean GPU ms). This is a solver-only throughput estimate. The nearest-rank p95 in the scorecard pools all frames for each model and stroke. Dig time averages frames 42–74 and hold time averages frames 161–220.

[The CPU overlap scanner](../../04-EXAMM-2/Dense3D/Geometry.cpp) rebuilds a spatial grid from the post-projection positions and counts each overlapping pair once. At frames 74 and 220 it records nearest-rank p99 penetration among overlaps, mean penetration and the number of pairs overlapping by more than half their combined radii. Frame 100 measures lift at the start of the stationary hold. The final-second RMS compares frames 160 and 220 on all IDs. Mid-cohort retention and signed vertical displacement follow the grains above 75 mm at frame 160. Counts include airborne grains. These measurements alone cannot determine realistic scoop retention.

## Scoring

`Score.cjs` verifies frame totals, telemetry, ordering and summary consistency before writing `scorecard.csv` and `decision.json`. A successful execution means the measurements are readable. Consult the decision fields for the outcomes.

The project goal is at most 70% of TRACE's mean GPU time on **each** path. Treating successive frames as independent would greatly overstate confidence. A sample here combines two adjacent repeats with reversed order. For each path we compute the EXAMM - 5 and TRACE mean times X and Y within every such block.

1. Require overall mean X ≤ 0.70 × mean Y.
2. For D = X − 0.70 Y, require a one-sided Student upper confidence bound on mean D at or below zero. The upper limit is mean D + t × sample standard deviation / √blocks. This assumes approximately normal independent block differences.
3. Require a distribution-free one-sided upper bound on the median block ratio X/Y at or below 0.70. The bound uses the binomial sign test with independent blocks. Six blocks make the largest observed ratio the upper limit. With fewer than six the bound is blank and the timing gate stays closed.

Both bounds use a one-sided tail probability of 0.05/3 for the three paths, giving each family simultaneous coverage of at least 95% under its assumptions. Repeated GPU trials on one machine can remain correlated, particularly during thermal throttling or changes in background load. Keep the raw measurements for inspection.

The geometry screen requires no increase in mean p99 penetration or severe-pair count at dig and hold. Cache overflow in either paired arm invalidates the path. The separate all-arms overflow field includes controls. Lower hold movement and larger lift counts are diagnostic values only. A timing and geometry pass still requires independent tests of trajectory, vector impulse, energy balance, free fall, loaded rest and passive impacts. This benchmark concerns Sift's compact TRACE scene. It cannot establish superiority over the published full-width model.
