# EXAMM‑18 | Compact recurrent contacts

**Experimental release, 16 December 2026.** [Benchmark results](Results/Report.md) cover the auger, local contact audits and physical checks. In Windows select **EXAMM - 18** in the Auger, Cat Drop or Poop Patrol model list. In the web client the model is available in the Auger selector and the main AI Model selector, including Bottle. Existing defaults and EXAMM‑17 remain available.

## Changes from EXAMM‑17

- **New native EXAMM network.** Eight searches of 224 candidates started from fresh graphs. EXAMM from EXACT performed evolution, inheritance, recurrent backpropagation and Adam updates on CPU. The 180-parameter winner carries one float per retained contact. EXAMM‑17 uses 346 parameters. No Torch or GPU training was used.
- **Inputs and targets.** The 11 inputs retain friction coefficients, restitution, normalized stiffness, approach, slip, rolling speed and previous normal impulse. Two dimensionless slip and rolling observations replace signed gap and the wall bit. Their scales use material coefficients and the larger of previous normal impulse per reduced mass and nonnegative approach speed. The network has no access to the next impulse. Centered restitution and compliance inputs and a narrower target range for the last two outputs reduce tanh saturation. Decoding restores the physical range. Collision geometry, projection, recovery and integration remain explicit. This is a hybrid solver.
- **Contact storage.** Adjacent threads now access adjacent entries in each history bank for a given slot. The stride is the allocated capacity, so adding grains cannot move stored keys. Contact IDs, precision, capacity and the 1,200 Hz physics clock are unchanged. Every active grain still participates. The prepared tray retains its existing wake policy.
- **Six simultaneous impulse iterations.** The earlier [four-pass trial](Results/FourPass/checks.txt) failed both resting-drift checks. Six passed those checks. EXAMM‑17 uses eight. The checks informed this decision and are development diagnostics. Two exploratory driver runs wrote the wrong number of material components and were discarded. The final six-pass driver writes all four material components and passes stiffness separately.

## Interpreting the benchmark

The paired GPU test used a GeForce RTX 5070 Ti. Browser hardware timestamps bracket the complete compute pass. The per-stage breakdown comes from a separate instrumented frame that splits dispatches into passes, so those numbers are approximate. Identical seed hashes, size distribution, mat and 150 RPM are required. Model order reverses on alternate trials. Timing excludes compilation and initial filling. No other SIFT workloads ran during the paired timing tests.

At 300,000 grains the median time in the impulse iterations fell from 53.15 to 28.64 ms. The combined neighbour and neural contact pass took 32.11 and 31.85 ms respectively. At 120,000 grains the corresponding impulse times were 12.45 and 5.37 ms. The measured gain is primarily in contact iteration. This experiment does not isolate the effect of network size from the other changes.

Rendered FPS counts completed submissions in headless Edge with the actual scene, controls and adaptive workload. The test leaves the app's variable timesteps, queue limit, frame pacing and shadow policy enabled. The completion callbacks measure finished GPU submissions. Display scanout was outside the test. The fixed-work GPU measurement is the appropriate comparison for equal simulated time. The Windows D3D11 timing mode renders into the existing check camera target and times equal work at 20 ticks per frame. It excludes the desktop compositor. Mobile FPS remains unmeasured. The Windows auger passed transport, throttle, refill and material changes. Cat Drop and Poop Patrol passed their smoke tests, including pickup, disposal and watch articulation. The initial build logged the same possible uninitialized wall warning in Game17 and Game18. The wall structure assigns all four fields before any early return. No corresponding runtime failure appeared in the checks.

The contact audits compare both cells with identical synthetic labels. The independent pile comparator is the [existing 24 kHz soft-sphere DEM](../20-EXAMM-17/Reference/README.md), which has its own material and penetration limitations. Neither establishes measured litter accuracy. Contact score improvements do not guarantee better results for every bulk metric. The 22 checks cover the prepared cone, recorded discharge, coefficient sweep and basin behavior.

## Result limits

On this run EXAMM‑17 missed the bare height limit and narrowly missed the mat drift limit (0.10154 mm against 0.1 mm). EXAMM‑18 passed all 22 checks. Median bare-floor height error fell from 29.17% to 13.96% across four replays. On the mat, median R90 error increased from 13.57% to 15.95%. Both remained under 20%. The worst EXAMM‑18 height error was 19.76%, so future passes are not guaranteed. The 300,000-grain workload still advances only 273 ms per second in the measured browser, or about 11 FPS. Use the 120,000-grain case for interactive comparisons.

## Reproduce

The [PowerShell launcher](Run-Benchmark.ps1) runs the complete comparison from this directory in a paired SIFT and SiftWeb workspace. Use `./Run-Benchmark.ps1 -IncludeWindows` for a new measurement or `./Run-Benchmark.ps1 -ReportOnly` to review this one. If the app and static client are in separate locations, supply `-WebRoot` with the path to SiftWeb/public.

Use Python with NumPy, Node and Playwright, Edge with hardware WebGPU and timestamp queries, and the paired local static client. From this folder, set SIFT_WEB to the public directory and PLAYWRIGHT_MODULE to the installed Playwright package if it is outside Node's search path. Run the following command with an unused output directory. It measures both solvers, repeats the discharge tests, and writes Report.md with raw data. It exits nonzero on incomplete results or an EXAMM‑18 physical failure.

~~~powershell
python -B Bench/run.py "$env:TEMP/SIFT-18-comparison"
~~~

For a Windows-only test use `./Bench/Windows.ps1 -Results "$env:TEMP/Windows18"` from this directory. It launches the local player with the flags `-sift-auger-check <directory> -sift-compare` and records windows.csv. The normal interactive scene keeps its original clock and frame cap.

For a CPU-only review of the bundled artifacts use these commands. The first regenerates the audit in memory and checks the shader export. The second checks and summarizes stored measurements. The last checks the individual physical thresholds.

~~~powershell
python -B Train/freeze.py --verify
python -B Bench/run.py Results --report-only
python -B Bench/accuracy.py Results/18 --check
~~~

### Training

Use the prepared [native contact study](../NativeContacts/README.md#reproduction) for the pinned C++ engine, build artifacts and the exact same 20,441 training and 2,700 validation histories. The trainer verifies the hashes of both data splits. It reuses the 11-input, four-output native host interface named 17 and the original weighted mean square loss. It imports no EXAMM‑17 network weights. The recurrent depth is one, with tanh nodes, up to ten hidden nodes and at most 224 active parameters. Selection includes a cost for parameters and recurrent state. Each of the eight finalists receives four stages of four native fitting iterations over the entire training split. Validation [ranks all 32 checkpoints](Train/validation.csv). Checkpoint 3 of seed 18105 won. The final [CPU audit](Train/audit.json) also includes a reset-memory control and a separate 3,000-impact split.

For a fresh training directory, point the second argument to the completed native contact study. The freeze step updates this folder's contact artifacts. After changing the export, regenerate the shaders and rebuild the Unity player. The following commands assume LLVM-MinGW and a complete SIFT checkout.

~~~powershell
python -B Train/train.py "$env:TEMP/Study18" "$env:TEMP/SIFT-native-study" clang++.exe
python -B Train/freeze.py "$env:TEMP/Study18"
python -B ../../Tools/WebGPU/auger18.py
python -B Bench/parity.py "$env:TEMP/Study18" clang++.exe
node Bench/parity.cjs "$env:TEMP/Study18"
~~~

The parity checks replay 16 complete contact histories across the D3D11 and WebGPU exported cells. [D3D11 results](Results/d3d.json) and [WebGPU results](Results/web-parity.json) report maximum absolute output error. The upstream EXACT checkout was left unchanged.

