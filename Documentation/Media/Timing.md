# GPU timing for the scoop comparison

[Timing.cpp](Timing.cpp) loads the Grain, compact TRACE and EXAMM - 7 scene DLLs. It shares the [Direct3D 11 device, queries and grain checks](../../Approaches/05-TRACE/Benchmark/Bench.cpp) with the original benchmark. Each run starts a fresh world from the same 1,850,398 individual grains. TRACE and EXAMM - 7 use automatic scoop substeps. EXAMM - 7 uses learned neighbour weights.

The 12-slat scoop follows [DriveCheck](../../Assets/Scripts/Studio.cs) for 184 calls. The first 18 frames hold the scoop still. Lowering, sweeping, lifting, draining and tipping follow. Each call advances eight nominal steps of 1/480 second. CSV frame 1 corresponds to script index 0. The benchmark checks the initial bed byte for byte and verifies positions, radii and total mass at initialization and after frames 1, 101 and 184. It also checks that grains crossed 75 mm at lift.

Each pair of GPU timestamps spans one native update, including its output buffer copy. Loading, diagnostic readback, camera rendering and GIF encoding are outside the interval. The host waits for each sample before queuing the next update. Results include the first stationary calls without discarding warmup samples. Shared GPU activity and clock changes can affect timing. Display frame rate and image playback speed are separate from these measurements.

## Reproduce

Use PowerShell at the Sift root with LLVM-MinGW on Windows and a hardware Direct3D 11 device. Choose a fresh output directory. Close other GPU workloads before starting.

```powershell
New-Item -ItemType Directory -Force Checks/Timing
clang++.exe -std=c++17 -O2 -ffp-contract=off -Wall -Wextra -static -municode '-Wl,--threads=1' Documentation/Media/Timing.cpp -ld3d11 -o Checks/Timing/Timing.exe
if ($LASTEXITCODE) { throw 'Build failed' }
./Checks/Timing/Timing.exe Play/Sift_Data/StreamingAssets/Approaches Checks/Timing/Runs 3
if ($LASTEXITCODE) { throw 'Timing check failed' }
```

Use `Assets/StreamingAssets/Approaches` as the first argument when testing the project payloads before packaging the simulator. The final argument selects either one or three runs per solver. Three repeats rotate the starting solver so each occupies each slot once. The command prints the adapter and writes `frames.csv` with individual GPU milliseconds and `summary.csv` with one mean and nearest-rank 95th percentile per run. Average the per-run means for an equal-weight comparison. The 184 frames within one run belong to a single trajectory.

This timing experiment is separate from the [three-stroke comparison](../../Approaches/10-EXAMM-7/Check/README.md), which uses EXAMM - 6 in place of Grain and a longer stationary hold. The compact TRACE scene differs from the authors’ full network evaluated on Sand.

## Reading the measurements

The GIF headers and [phase chart](Stroke.svg) use the [second run set](Timing/summary.csv), taken after the other build, replay and rendering work finished. Each label is the arithmetic mean over 552 measured frames for that solver. The line chart averages the three measurements at each step, and the 95th percentile uses the nearest rank across all 552 frames. The [first run set](Timing/Concurrent/summary.csv) overlapped other work, including CPU replay and build tasks. Its means were 64.44, 106.38 and 87.50 ms for Grain, compact TRACE and EXAMM - 7. The large change in relative results cautions against generalizing the timing beyond these runs. [Raw first measurements](Timing/Concurrent/frames.csv) and [raw repeat measurements](Timing/frames.csv) are both preserved.

[Verified packaged files](Timing/assets.csv) · [Render log extracts](Timing/render.txt)

## Render and encode the comparison

The optional `-sift-reel` switch uses the [Windows build](../../Assets/Scripts/Studio.cs). It opens Grain, TRACE and EXAMM - 7 in sequence with their original DLLs. It saves the same particle buffer through two cameras at frames 1, 4, 7 and every third frame through 184. The cameras look down at 53° and 26°. The 832 × 720 images are supersampled relative to the finished 364 × 315 panels. The renderer uses the normal grain material. Both cameras see the same scoop and particle state on each frame. Rendered output can vary slightly between runs because of parallel GPU updates.

The combined GIFs have 62 frames each. An 80 ms display interval stretches 50 ms of simulated time so the lift and fall are easier to see. The last frame holds for 480 ms. The clock marks simulated time. Every panel advances at the same time, regardless of solver cost.

Run from the SIFT root after [building the simulator](../Development.md). Choose an empty capture folder and allow space for 372 PNGs. Use Node.js with Sharp 0.35.5.

```powershell
$frames=(New-Item -ItemType Directory -Path Checks/Reel).FullName
$proc=Start-Process -FilePath (Resolve-Path Play/Sift.exe).Path -WindowStyle Hidden -Wait -PassThru -ArgumentList @('-force-d3d11','-sift-reel',('"{0}"' -f $frames),'-logFile',('"{0}"' -f "$frames/capture.log"))
if($proc.ExitCode -or !(Select-String -LiteralPath "$frames/capture.log" -Pattern 'PASS comparison capture' -Quiet)){throw 'Capture failed'}
npm install --prefix Checks/ReelTools sharp@0.35.5
$env:NODE_PATH=(Resolve-Path Checks/ReelTools/node_modules).Path
node Documentation/Media/Scoop.cjs $frames
```

[Scoop.cjs](Scoop.cjs) checks counts, trial order, raw timings, image content and GIF frame counts. It uses the saved CSV files under Timing. To reproduce the phase chart alone, omit the frame directory. [Results.cjs](Results.cjs) regenerates the separate GPU and Sand result summaries. To rebuild the literature overview, pass the downloaded [TRACE v2 HTML](https://arxiv.org/html/2609.02991v2) to [Context.cjs](Context.cjs).
