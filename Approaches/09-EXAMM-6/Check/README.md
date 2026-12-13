# Ninth scene hardware checks

Run from the project root after rebuilding the simulator. Requires Windows, LLVM-MinGW, Node.js and a Direct3D 11 hardware adapter. Use a fresh results folder. This harness loads the installed DLLs and their kernels directly.

```powershell
$check = 'Approaches/09-EXAMM-6/Check'
node "$check/Test.cjs"
& "$check/Run.ps1" -Compiler clang++.exe -Results Checks/WallGPU -Assets Play/Sift_Data/StreamingAssets/Approaches -Profile -Probes -Repeats 2
node "$check/Score.cjs" Checks/WallGPU
node "$check/Report.cjs" Checks/WallGPU
```

Check a completed run of the Windows simulator with `node "$check/Player.cjs" PATH_TO_LOG` after following the [scene-cycle instructions](../../../Documentation/Development.md). The [recorded cycle](../Results/player.csv) checks the bed before and after use, reset and reload. [Software tests](../Results/kernel.txt) also cover learned response, contact history, free flight, loads, isolated impacts and empty dispatches.

## Hardware experiment

Each trial reuses the same 1,850,398-grain bed and one of three pose sequences. Straight uses 12 slats, tilt uses 7 and the curved stroke uses 17. There are 220 frames of eight 1/480 s ticks per trial. Five configurations run twice in balanced order on each path. The profile uses nine extra instrumented runs. The time unit in the report is GPU milliseconds for one simulated 1/60 s interval. Rendering, geometry scans and CPU readbacks are outside the measurement. Independent test count is the number of trials, not the number of frames.

The 30% time objective uses the installed **compact** TRACE with Auto substeps. The independent sphere scan measures overlap at frame 74 and at the end. Both 99th-percentile depth and count above half the sum of the two radii must be no worse than the comparator. A time pass requires confidence bounds on the mean difference and median ratio from at least six reversed pairs. Two repeats provide one pair. The measured means already miss the threshold. A new timing campaign makes sense once the means and overlaps qualify.

[Interactive report](../Results/GPU/Report.html) · [Pose inputs](../Results/GPU/strokes.csv) · [Trial records](../Results/GPU/summary.csv) · [Profiles](../Results/GPU/profile.csv) · [Asset hashes](../Results/GPU/assets.csv) · [Rail tests](../Results/GPU/probes.txt)

The hardware harness reuses the archived native host and independent geometry scanner. No historical scene or TRACE training run is updated. These stress tests make no claim about the original TRACE paper datasets. See the [Sand harness](../Paper/README.md) for those experiments.
