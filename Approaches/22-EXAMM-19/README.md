# EXAMM‑19 | Recurrent material contacts

**Research build, 16 December 2026.** [Scene checks](Results/smoke.txt) cover both clients. [Paired measurements](Results/Report.md) compare the frozen model with EXAMM‑18 on the same computer. Choose **EXAMM - 19** in Auger, Cat Drop or Poop Patrol on Windows. In the local web client it is available in the Auger selector and the main AI Model list for Cat Drop, Poop Patrol and Bottle. Defaults and earlier approaches are preserved.

## Observed results

![Paired frame rates and error by response](Results/Comparison.svg)

The final Windows build improved rendered FPS by 30.1% at 120,000 grains and 20.1% at 300,000. The browser gained 63.9% and 38.8% under the same 20-tick frame budget. The larger Windows measurement is close to the target. Its two individual blocks ranged from 21.37 to 22.01 FPS. These timings are specific to the test setup.

Mean relative contact error fell 32.8%. Rebound and recovery account for the gain. Sliding and rolling errors each rose about 0.5%, and pooled RMSE rose 0.29%. The initial 22 physics checks passed. The [repeatability audit](Results/Report.md#repeatability-against-dem) failed one of 40 checks. In the last bare-floor replay the height containing 99% of grain tops was 7.009 mm compared with 5.452 mm in DEM, an error of 28.55%. The median bare-floor radius error fell from 6.37% to 4.33%. The median height error increased from 12.99% to 15.02%.

The next accuracy priority is the sliding transition under changing load. Include sustained and reversing shear sequences with simultaneous contacts. Score the head independently, retain endpoint checks, and measure the distribution of repeated pile heights against the same DEM recording. See the [development log](Results/Development/README.md) for the controlled implementation trials and limitations.

## Question and limits

Can the same four learned responses become more accurate while SIFT advances more frames per second? The goals were a 20% increase in FPS and a 20% decrease in the mean of four per-response RMSE ratios relative to EXAMM‑18. This metric gives the small and large outputs equal influence. We also report pooled RMSE, each component, restitution, resting drift and pile errors. An aggregate improvement cannot establish a 20% improvement on every response or on the motion of the bed.

[The contact teacher](../NativeContacts/prepare.py) is a synthetic reduced-mass return map with history. The 24 kHz soft-sphere DEM trajectory fixtures are a separate computational reference for pile geometry. These are development diagnostics with assumed material properties. No laboratory, commercial MPM or published TRACE equivalence is claimed.

## Learned and explicit work

Every admitted pair and surface contact calls the same 191-parameter native EXAMM graph. Its single recurrent value follows the contact key. [The exported cell](Train/Cell.hlsl) computes sliding mobilization, rolling mobilization, restitution and normal recovery from the same 11 observables as EXAMM‑18 plus contact memory. The two slip-demand ratios use pre-step kinematics and prior load. They never use a future impulse or a response label. The outputs are converted from training units and clipped to their physical range.

The material sliders provide inputs. They also define the range over which the sliding output interpolates and the scale of rolling resistance, as in EXAMM‑18. A new impact at or above 0.065 m/s uses predicted restitution, including at both slider endpoints. The two old branches that forced zero or one have been removed. A persistent contact does not create a second impact. The network still runs for it. There is no response memoization or analytic substitute for any of the four learned responses.

The surrounding solver remains hybrid. Bin lookup, contact geometry, impulse projection, wall handling, gravity and integration are explicit. One 1,200 Hz tick evaluates the network for every accepted contact, then uses the resulting material law in all six simultaneous impulse passes. The contact budget, history precision, warm starting, prepared-bed wake policy and step size are unchanged. As before, a saturated grain can drop contacts, which the auger tests monitor.

## Training and model selection

- Only the C++ EXAMM engine from EXACT performed evolutionary search, inheritance, backpropagation through time and Adam updates, all on CPU. Python prepares arrays, starts processes, ranks validation results and verifies exports. GPU tests are post-training inference. There is no PyTorch training.
- [Initial search](Train/train.py) used eight fresh, two-island searches of 320 candidates each with seeds 19037 through 19170 in increments of 19. The host configuration called version 17 is the compatible 11-input, four-output interface. It supplies data and compiled native code. The search starts without a previous model. The [inputs](Train/manifest.json) cover 20,441 training and 2,700 validation histories of 16 steps. Five successive full-data refits per seed produced [40 checkpoints](Train/validation.csv). Ranking used the mean of per-output validation RMSE divided by the corresponding EXAMM‑18 validation RMSE, multiplied by one plus 0.0005 per parameter.
- The first [winner](Train/Initial/audit.json) from seed 19113 passed aggregate contact checks but missed the original impact fixture’s strict endpoint assertion after the hard-coded endpoint branches were removed. This motivated a further development cycle. The first range-conditioning experiment improved boundary fidelity at the expense of intermediate values.
- [Native endpoint refinement](Train/endpoints.py) compresses the restitution observation and training target together to limit tanh distortion. Eight refits start with the first winner’s topology and weights. Additional synthetic impact histories pair unchanged slip, spin and prior loads with each endpoint in equal proportions. A small training margin beyond the decoded saturation limits rewards reaching both bounds. Only the training labels receive this margin. There is no special output rule at inference.
- [Selection](Train/bounds.csv) first minimized misses at the original absolute tolerance of 0.00001 on 4,000 first-impact validation examples, then minimized mean relative RMSE on the original validation split. Run 5, stage 2 won with 29,441 training histories and 3,340 validation histories during fitting. It used a 1.6% training margin. Each of the 24 candidate checkpoints came from native EXAMM. The [final audit](Train/audit.json) includes a separate seed, impact histories and a memory-reset control. Earlier audit data and endpoint checks informed development. Treat the accuracy results accordingly.

## GPU implementation

The auger places the same four-float grain records in Morton order once when filling. This improves locality without changing the initial multiset of positions and radii. Windows compares every GPU record after sorting. WebGPU compares canonical SHA‑256 digests. Storage order changes grain IDs and can change floating-point contact order. The other scenes preserve their original IDs.

The spatial hash uses 235 cells per metre. Query bounds still come from the physical reach, including the same speculative gap. Threads collect accepted neighbour IDs before entering the recurrent network so adjacent lanes can evaluate it together. D3D11 uses separate columns of group memory. WebGPU uses a private list. A compact slot-major layout stores the first and second halves of the contact budget in separate buffers. The Windows auger uses a 32-byte velocity and spin record. The interactive scenes and browser retain their existing 48-byte interface. The native network has 11 more parameters than EXAMM‑18. The speed gains measure the complete solver implementation.

## Reproduction

Use the [native CPU environment](../NativeContacts/README.md#reproduction), Python with NumPy, LLVM-MinGW, Node, Playwright and Edge with a hardware WebGPU adapter and timestamp queries. Run from this directory. Set SIFT_WEB to the static public directory. For an installed copy the Unity project and the static client may be in different locations.

~~~powershell
python -B Train/freeze.py --verify
python -B Bench/check_contract.py --results Results
python -B Bench/accuracy.py Results/19 --check
python -B Bench/run.py Results --report-only
~~~

Add `--strict-repeats` to the report command to return a nonzero exit code when any repeated EXAMM‑19 geometry check exceeds its limit. The supplied results have one such miss. The default exit code follows the 22 full checks while the report displays both outcomes.

Use a new output directory for fresh timings. Keep other GPU workloads idle. The first command runs the WebGPU tests. The next two add the separate Windows measurements and combine the report.

~~~powershell
python -B Bench/run.py "$env:TEMP/SiftComparison19"
./Bench/Windows.ps1 -Results "$env:TEMP/SiftComparison19"
python -B Bench/run.py "$env:TEMP/SiftComparison19" --report-only
~~~

To repeat training, start from the completed native contact data and engine build. The first freeze saves the initial winner required by the second step. On a checkout already containing the final winner, use the saved Initial directory or run training in a clean copy. The freeze and export commands update the research artifacts and shader sources. Rebuild the Windows player after exporting.

~~~powershell
python -B Train/train.py "$env:TEMP/Evolution19" "$env:TEMP/SIFT-native-study" clang++.exe
python -B Train/freeze.py "$env:TEMP/Evolution19" --initial
python -B Train/endpoints.py "$env:TEMP/Refit19" "$env:TEMP/Evolution19"
python -B Train/freeze.py "$env:TEMP/Evolution19" "$env:TEMP/Refit19"
python -B ../../Tools/WebGPU/auger19.py
python -B Bench/parity.py "$env:TEMP/Cell19" clang++.exe
node Bench/parity.cjs "$env:TEMP/Cell19"
~~~

The [D3D11](Results/d3d.json) and [WebGPU](Results/web-parity.json) parity tests compare 16 complete 16-step sequences to the CPU reference with a maximum absolute tolerance of 0.0001. The contract check also checks both shader targets, the selected model and the benchmark hashes.
