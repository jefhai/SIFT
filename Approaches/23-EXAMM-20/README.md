# EXAMM-20 | Real-time granular contacts

**Research build, 16 December 2026.** [Rendered frame rates and accuracy](Results/Report.md) · [Scene checks](Results/smoke.txt) · [Development measurements](Results/Development/README.md)

## Using the profiles

Select **Auger → AI Model → EXAMM - 20** in the Windows player or **EXAMM-20** in the local WebGPU client. Select **300,000** grains, leave the mat enabled and set 150 rpm. A single model automatically handles the release transient and subsequent transport. There is no accuracy switch. The previous constant-rate solver is an internal benchmark control.

The target is an average of 60 completed frames per second over the first 600 frames with 10 simulated seconds of motion. The corrected Auger solver measured **71.18 FPS on Windows** and **70.53 FPS in Edge**, including the initial fall. This does not guarantee a 16.67 ms deadline on every frame. The main risks are long-term settling drift, the limited number of contacts stored per grain and dependence on the test materials.

The refitted cell is also available in Cat Drop and Poop Patrol on Windows, and in those scenes and Bottle on the local web client. Those scenes retain their 1,200 Hz integration and existing activation policy. The 300k measurements apply only to Auger. The default menu selection and earlier approaches are preserved.

The [extracted public Windows ZIP](Results/windows-release.csv) was tested separately on the same workload and averaged **69.50 FPS**. It also passed the transport, throttle, refill, material and model-switch checks.

## Accuracy result

**21 of 22 checks passed** on the first full run. The bare-floor pour height was 6.63 mm versus the 5.45 mm DEM reference, an error of 21.67% against a 20% limit. All four additional pours met that height limit. No directed contact was dropped in the 600 end-of-frame snapshots from the 300,000-grain moving bed. At two seconds the idle bed retained about 11.7 times the kinetic energy per kilogram of EXAMM-19. Residual motion remains an open issue even though drift passed on both smaller reference piles. See the [full measurements](Results/Report.md) for repeatability, the fixed-rate control and all four learned responses.

![Pile and pour errors before and after the refit](Results/Correction.svg)

## What changed

A smaller recurrent model predicts the same four material responses. The discrete contact solver evaluates the cell at every accepted grain or surface contact on every physical tick, then reuses that prediction within the tick’s impulse iterations. No response lookup, per-grain sleep shortcut or replacement material law was introduced.

| Auger setting | EXAMM-19 | 20 fixed-rate control | EXAMM-20 |
|---|---:|---:|---:|
| Cell parameters | 191 | 131 | 131 |
| Contact evaluations per second per persistent contact | 1,200 | 1,200 | 840 then 420 |
| Ticks per 1/60 s | 20 | 20 | 14 then 7 |
| Jacobi projections per tick | 6 | 4 | 4 |
| Contact slots per grain | 24 | 24 | 36 |
| Bytes per contact | 32 | 24 | 24 |

All profiles use a hybrid integrator. The EXAMM network predicts sliding and rolling mobilization, restitution and normal recovery. A single recurrent state follows the contact key across changes in neighbour order. The 11 observations include material inputs, velocities, prior load and relative slip demand. Material limits scale the outputs. The solver explicitly handles neighbour searches, geometry, gravity, impulse projection, wall nonpenetration and motion. The network runs on persistent contacts as well as new impacts. Rebound is applied only on impact. The pre-existing prepared-bed activation policy in the interactive scenes remains separate from the all-grain Auger test.

The EXAMM-20 contact record stores six half-precision impulse components, half-precision state and sliding coefficient, a full-precision normal velocity target, a 21-bit contact key and 11-bit rolling resistance. Arithmetic uses single precision. Two allocations hold the contact records. At 300,000 grains the Auger solver uses 259.2 MB for contact history in two allocations, each below 128 MiB. The fixed-rate control uses 172.8 MB and EXAMM-19 uses 230.4 MB. These figures exclude other buffers and rendering.

### Correcting the release and resting loads

The first attempt used the same projection gain four times. Errors accumulated in resting piles, with the bare cone losing about 16% of its height relative to the reference. The solver now retains the supported impulse across ticks, with a cap on one-off impact impulses. A nonstationary Jacobi update alternates larger corrections and smaller damping passes. The four weights are 4.4, 1.8, 6.0 and 1.4, scaled by the larger contact count of the pair and capped at 0.58. Isolated contacts still use the full projection. The fractional part of the existing dropped-contact counter carries the local pass number and is cleared before integration. This requires exactly four passes.

The first dense impact occurred between the old 100 ms snapshots. A higher-frequency check exposed a spike in overflow around 150 ms. The solver now divides every nominal 420 Hz interval into two half steps for 250 ms whenever a refill or batch increases the active count. Observation stiffness, gravity, integration, rotating geometry, look-ahead and overlap recovery all use the actual time increment. Every new substep evaluates the learned contact law. The release interval contains 210 physical updates and the remaining 9.75 s contain 4,095, for 4,305 in the full run. Repeated releases renew the finer integration period. Measurements count those extra steps.

The minimum contact horizon is 26 µm. Stronger recovery begins beyond 210 µm of overlap. Consecutive blocks of 32 grain IDs share the search direction for GPU locality. Projection rewrites only the impulse words. The same network supplies the predicted material outputs throughout. Changes to timestep, precision, iteration weights, search order and memory traffic all affect results. The speed difference cannot be attributed to the network alone.

## Training and evidence

The native CPU EXAMM search uses the prepared [NativeContacts](../NativeContacts) engine and its EXAMM-17 data schema. The version number 17 in the training profiles selects this schema. Training and selection use the CPU exclusively. Python prepares arrays, launches the native jobs, ranks validation records and exports the frozen cell. The GPU runs inference and solver tests.

Eight independent searches proposed 280 candidates each. The search limits are seven hidden nodes, four levels and 160 parameters. Each seed received five additional native fitting stages. [The ranking](Train/validation.csv) first counts rebound endpoint misses on 4,000 examples, then uses mean relative RMSE against EXAMM-19 with a parameter penalty. Fit/20095/3 won with zero endpoint misses. [The data manifest](Train/manifest.json) identifies 29,441 training and 3,340 validation sequences of 16 steps, including added endpoint examples. [The audit](Train/audit.json) records the CPU reference replay, a state-reset ablation and errors on additional synthetic histories. The [initial winner](Train/Initial/audit.json) missed the desired accuracy. A second [native refit](Train/Refit/rank.csv) trained on mixed-frequency histories with more sustained, slow contacts. Eight native fitting chains used three learning rates each. The CPU ranking first requires rebound endpoints, then weights the average and largest relative error on both datasets with a small parameter penalty. Runs/1/1 kept 131 parameters. The [additional 5,000 histories](Train/Refit/fresh420.json) show lower errors on all four responses versus the initial EXAMM-20. The largest change is a 60.8% reduction in recovery RMSE. The comparison with EXAMM-19 remains mixed. See the report for both distributions.

The 22 physics checks reuse the [EXAMM-17 thresholds](../20-EXAMM-17/check.py), with a 24 kHz soft-sphere DEM reference for piles, a separate impact fixture and full-bed diagnostics. The mat fixture assigns the floor the mat material for an isolated surface test. These fixtures informed development. They do not establish laboratory accuracy, equivalence to another published solver or generalization to other materials. A profile can pass a tolerance while still having measurable drift. The supplemental 300k transport test reads the final tick of every frame, so it can miss transient losses earlier in each frame.

## Reproduction

Run from this approach directory. To check the Windows hashes, extract the release ZIP and point --player-root at the directory containing Sift.exe. The packaged release was built from the public source. The original development-player hashes are archived separately in Results/runtime.json. Python with NumPy, Node, Playwright, hardware WebGPU in Edge and the Windows player are needed to repeat the measurements. Check out the gh-pages branch at tag examm-20-web in a separate folder. Set SIFT_WEB to its root and PLAYWRIGHT_MODULE to Playwright if needed. Use separate empty output folders. Run one timing job at a time. The benchmark disables the Windows presentation cap, renders to a 1366 × 768 target and synchronizes GPU completion at block boundaries. The headless Edge test times completion of submissions including rendering. Neither measures monitor presentation or touch latency.

```powershell
python -B Train/freeze.py --verify
python -B Bench/verify.py
./Bench/Windows.ps1 -Results Replay
./Bench/Windows.ps1 -Results Replay/Long -Endurance
Copy-Item Replay/Long/windows.csv Replay/long-windows.csv
node Bench/rendered.cjs Replay --fixed
node Bench/rendered.cjs Replay --endurance
node Bench/performance.cjs Replay
python -B Bench/parity.py Replay clang++.exe
node Bench/parity.cjs Replay
python -B Bench/accuracy.py Replay/19 --model 19
python -B Bench/accuracy.py Replay/20 --model 20
python -B Bench/accuracy.py Replay/20fast --model 20 --fast
python -B Bench/transport.py Replay/19
python -B Bench/transport.py Replay/20
python -B Bench/transport.py Replay/20fast
1..4 | ForEach-Object { python -B Bench/accuracy.py "Replay/Repeats/$_" --fast --quick }
Copy-Item Results/Development Replay/Development -Recurse
python -B Bench/run.py Replay --report-only
python -B Bench/plot.py Replay
```

A failed physical threshold returns a nonzero status and is retained in the report. For a new training run, use an isolated copy of the source tree. Run `python -B Train/train.py WORK PREPARED_NATIVE_CONTACTS clang++.exe` using the compiled engine and Impact data from NativeContacts. Then run `python -B Train/freeze.py WORK` to save the first winner. Run `python -B Train/refine.py WORK REFIT` and `python -B Train/refine.py --promote REFIT` for the mixed-rate training. Regenerate the shaders with `python -B ../../Tools/WebGPU/auger20.py` from the paired source checkout, then rebuild the Windows player with Unity 6000.5.6f1 and Assemble.Build. Parallel CPU evolution may produce different winners.
