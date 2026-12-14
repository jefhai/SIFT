# EXAMM - 12 bench

[Timing and quality results](../../../Documentation/Media/Solvers12/README.md) · [Timing host](Trial.cpp) · [Dense monitoring](TrialDense.h) · [Pulse host](Transmission.cpp) · [Offline report](Report.py)

## Run the comparison

The native Windows hosts open the packaged DLLs against a shared D3D11 structured buffer. A graphics adapter is required to collect new measurements. Report generation runs entirely on the CPU. It uses Python 3.10 or newer and NumPy for the pulse traces.

Build the DLLs and shaders first. From the Sift root, use LLVM-MinGW clang++ and choose fresh capture folders. The examples use the standard packaged asset path. To test a separate build, point `$assets` at its directory of numbered approaches.

~~~powershell
$b = 'Approaches/15-EXAMM-12/Bench'
$assets = 'Assets/StreamingAssets/Approaches'
$w = 'Checks/Examm12/Bench'
& "$b/Build.ps1" -Compiler clang++.exe -Out $w
python -B "$b/Capture.py" $assets "$w/Final"
if ($LASTEXITCODE) { throw 'Capture failed' }
python -B "$b/Report.py" "$w/Final" --assets $assets --out "$w/Report"
~~~

[Capture.py](Capture.py) streams SHA-256 hashes for the selected bed assets, DLLs and shader binaries before and after all four runs. It checks that the same adapter and hosts completed each phase. GPU timings, summary statistics and selected pulse tracks are written to disk. Full particle snapshots stay in memory. The optional `--check-only` flag checks the asset inventory without opening a D3D device. The `--assets` option in [Report.py](Report.py) rechecks the same binaries against the capture manifest.

Call `python -B "$b/Report.py"` without arguments to check the bundled measurements and redraw the archived figures. With a capture directory argument the script reads the raw recordings and verifies the individual pulse traces. The optional `--parts All Dense Native Pulses` list accepts any subset. The output folder defaults to [Solvers12](../../../Documentation/Media/Solvers12/README.md). Use `--out` to preserve the bundled measurements.

## Timing

The full comparison runs 14 GPU scenes, including Grain, the local compact TRACE implementation and EXAMM versions 1 through 12. Talus uses a separate CPU representation. EXAMM - 10 runs its default DEM branch. EXAMM - 11 and EXAMM - 12 use the standard `Open` export. [Trial.cpp](Trial.cpp) calls `Queue` and the render callback directly. The schedule starts three slots later on each repetition. Each fresh scene reads the prepared bed with 1,850,398 original IDs and approximately 8.358 kg of material at the reference density. The prescribed 12-slat stroke spans 184 simulated frames. Eight 480 Hz input ticks advance each frame. The three 400 Hz solvers must report exactly `floor(5 × ticks / 6)` cumulative transitions, ending at 1,226.

Each GPU interval covers one solver advance. Disjoint timestamps fail the run. The host separately measures CPU submission and total wall time through the GPU query wait. Drawing, scene initialization, full readbacks and geometric inspection sit outside those intervals. Startup frames remain in the series. The diagnostic snapshots can affect subsequent cache and clock conditions. Reported times describe this isolated host and workload.

[Plot.py](../../../Documentation/Media/Solvers12/Plot.py) validates the order and timing of every frame, recomputes milliseconds from raw device ticks and checks 13 quality snapshots per solver. For each repeat it uses the arithmetic mean and nearest-rank 95th percentile over 184 samples. It averages each statistic over the three repeats. [StrokeTime.py](../../../Documentation/Media/Solvers12/StrokeTime.py) verifies that seven non-overlapping phases account for every frame. [Target.py](../../../Documentation/Media/Solvers12/Target.py) tracks the percentage reduction in cumulative time against compact TRACE. It applies the 30% target to mean GPU cost over the whole stroke. The paired count compares equal repeat numbers. Three repetitions describe observed variation and provide limited evidence about statistical uncertainty.

Other timing modes include `0` for one EXAMM - 12 run, `1` for one full rotation, and `focus1` or `focus3` for Grain, TRACE, EXAMM - 10, 11 and 12. Only three-repetition captures qualify for the timing charts. Use `Capture.py --focus` for a shortened comparison with three repetitions of the five named scenes.

## Dense stroke

[TrialDense.h](TrialDense.h) reuses the [EXAMM - 9 monitor shader](../../12-EXAMM-9/Check/TrialShader.h) for all five solvers. It collects 368 states at four-tick input intervals. The shader checks the original radii, counts overlapping sphere pairs and marks a pair as severe when penetration exceeds half the sum of radii. It also counts centres above 75 mm and measures tray intrusions beyond 1 µm. CPU pair and boundary checks verify the initial readback and frames 74, 101 and 184 in each scene. This instrumentation runs separately from timing.

[TrialVerify.py](TrialVerify.py) checks every record for consistent counts, timing, sampling order and CPU checkpoints. The geometry trace records both the requested and realized time. [Timeline.py](Timeline.py) plots only the 122 coincident states at 40 Hz, one for each group of 12 input ticks. The final matched sample is frame 183. The matched peak can differ from the highest individual observation. Counts above the lift threshold include airborne grains. Sphere interpenetration measures geometry and cannot by itself establish realistic dynamics.

Mode `denseNative12` advances one input tick at a time, checks the 400 Hz clock and records all 1,226 distinct states of EXAMM - 12. Use `denseNative10` or `denseNative11` for a separate archived-solver check. For isolated diagnostics the host accepts `denseGrain`, `denseTRACE`, `dense9`, `dense10`, `dense11` or `dense12`. The `denseCheck` mode tests the metric shader on an artificial fixture using D3D11 WARP without loading a solver DLL.

## Paired pulses

The [pulse protocol](../../13-EXAMM-10/Shake/Transmission.md) retains the full grain count. The host moves 35,812 IDs from the top of the prepared bed into a raised scoop, then starts each independent scene from the resulting identical positions. Each solver sees 12 and 21 slats. An initial 2.5 mm rise over 25 ms is followed by a hold, a positive pulse or a negative pulse in three fresh scenes. Each pulse translates 9 mm along the initial local x axis over 16 input ticks, then holds through 200 ms. The native host saves nine samples at 25 ms intervals per branch and checks the clearances at every input tick. It uses scratch copies of the binaries and modified seed and leaves the packaged assets intact.

The initial 16,637 interior IDs have local centres within 35 mm laterally and 47 mm longitudinally, with grain bottoms at least 5 mm above the slats. The conservative screen treats the floor as solid and extends the side and back walls. It excludes the open lip. Available clearance in millimetres is `min(y,53−|x|,64−|z|)−r`. The guard adds half the observed relative travel to the 5 mm margin and checks crossed poses as well as both ends of the interval. It also checks the start of each four-tick block. The matched population depends on the solver trajectories and the screening horizon.

[Transmission.py](Transmission.py) checks prepared bed hashes, initial positions and ID ordering. Its main table uses the same IDs across the five solvers for each slat setting. [TransmissionBands.py](TransmissionBands.py) fixes a further intersection across both slat settings and verifies the raw trace hashes. For lateral displacements H, P and N after the common rise, the signed response is `(P−N)/2`. A positive value follows the drive. A grain passes the two-direction test when both `P−H` and `H−N` exceed 0.05 mm. The mean, median and fraction passing measure different aspects of motion. Clearance screening reduces direct-contact confounding, though the measurement cannot reconstruct force paths or establish physical accuracy.

[Sensitivity.py](Sensitivity.py) checks the same fixed IDs against seven minimum signed displacements from 1 to 250 µm at 100 ms. For each pair of opposing pulses, the stricter of the two hold-relative responses sets the threshold that an ID can clear. Every threshold must give a subset of the count at the preceding threshold. The 50 µm column must match the main bidirectional measure. The archived CSV includes individual positive and negative counts and SHA-256 hashes of the IDs that clear both tests.

For a split capture, mode `prior` collects the four earlier solvers and `new` collects EXAMM - 12. Pass those directories in that order to `Transmission.py` and to `TransmissionBands.py --tracks`. A fresh joint capture is preferred for the standard report.
