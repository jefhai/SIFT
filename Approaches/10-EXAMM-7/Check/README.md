# Full-bed GPU and application checks

[Offline comparison](../Results/GPU/Report.html) · [Measurements](../Results/GPU/summary.csv) · [Controller samples](../Results/GPU/frames.csv) · [Scoop motion](../Results/GPU/strokes.csv) · [Asset hashes](../Results/GPU/assets.csv)

[Check.cpp](Check.cpp) loads native Windows DLLs into one Direct3D 11 harness. Every trial creates a fresh solver, verifies the packed bed and mass, and uses a prescribed tool pose for each of 220 frames. Each timed call advances eight nominal intervals. Work inside the GPU timestamp window includes local substeps and telemetry. Rendering, full-bed diagnostic readback and CPU overlap scanning are excluded. The 05 DLL is the archived compact TRACE implementation. This experiment does not time the authors’ reference software.

The straight, tilted and curved strokes use 12, 7 and 17 slats respectively. Each stops at frame 100. At frame 74 and the final frame a separate grid search examines overlapping pairs. The 99th percentile is taken among positive depths only. A severe pair overlaps by more than half its summed radii. The lift metric counts all grains above 75 mm, including airborne grains. The hold RMS metric compares positions at frames 160 and 220. None of these measures determines physical accuracy on its own.

## Run

From the Sift root use an unused output directory per run. The default build path is under Check/.build. Supply a path under Checks to keep local binaries outside the source tree.

```powershell
$check = './Approaches/10-EXAMM-7/Check/Run.ps1'
$assets = 'Play/Sift_Data/StreamingAssets/Approaches'
& $check -Compiler clang++.exe -Build Checks/Native7 -Assets $assets -Results Checks/Screen7 -Screen -Probes
```

| Mode | Work |
|---|---|
| No Results argument | Build tools, check the CPU schedule, grid and reporting tests. |
| -Smoke | One straight EXAMM - 7 trial. |
| -Screen | Three solvers on all three paths. Rotate order across strokes. [Screen.cjs](Screen.cjs) validates all 1,980 frames and generates the report. |
| -Repeats 2 | Run five configurations in both directions for each path. Includes uniform neighbour weights and disabled substeps. [Score.cjs](Score.cjs) uses whole runs for paired comparisons. |
| -Profile | Add separate per-stage measurements to the repeated experiment. |
| -Probes | Also verify gravity, four static holds and one downhill release with the packaged kernels. |

The saved study uses **-Screen -Probes**. Each configuration ran once per path. Use repeated measurements before drawing performance conclusions. The full mode and profiling are provided for future runs.

## Interpreting downhill release

The first hardware test rejected a run because the grain was behind its starting coordinate after 2.5 seconds. At 0.5 seconds the same grain was already 138 mm lower and 133 mm farther along the scoop axis. [Probes.cpp](Probes.cpp) now checks travel along the rail itself, retains the long drop check and records a separate high-frequency trace. The original four hold tests remain unchanged.

The new trace starts at exact tangent contact on the inclined face. With a purely vertical centre offset of one radius the initial sphere slightly penetrates the face. The trace tests travel along the rail tangent and bounds world height relative to the starting point until the grain has traversed 60 mm of the 64 mm half length. At 0.2 seconds it had moved 66.44 mm downhill. At step 176 it was beyond the scoop, with a positive z velocity of 0.60 m/s. By step 192 the tray wall had reversed that velocity to −0.42 m/s. The [measured path](../Results/GPU/probes.txt) includes the subsequent return across the tray. The travel distance after rebound warrants further study of rolling resistance on the tray floor.

Use the [application check](../../../Documentation/Development.md) and run `node ./Approaches/10-EXAMM-7/Check/Player.cjs PATH_TO_LOG` to check all scenes, EXAMM - 7 mass, mean height, retained histories, lost records and reset. The [software regression](../Software.cpp) and [inference parity test](../Parity/README.md) exercise small controlled inputs outside Unity.
