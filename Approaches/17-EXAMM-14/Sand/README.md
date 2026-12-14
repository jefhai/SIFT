# EXAMM‑14 on Sand

[Training dashboard and replays](Training.html) · [Summary](Results/Summary.csv) · [130 test cases](Results/Refine/Test.csv) · [Input manifest](../Data/manifest.csv) · [Litter scene](../README.md)

**Open Training.html locally with the adjacent files in place.** The dashboard shows the second training stage, its validation history and the final test results. Select 2D or 3D and a generation to replay the same validation scene alongside its MPM reference. Pause, scrub or rotate the 3D view. The 2D checkpoint selected for testing was generation 5, even though the latest replay is generation 20.

## Frozen evaluation

We trained separate 2D and 3D readouts against public Sand trajectories. Errors below use all test scenes. Each method receives the two initial positions for a 300-step forecast. The TRACE comparison uses the authors’ rounded per-scene results from [Table A.3](https://arxiv.org/html/2609.02991v2#A1.T3) and [Table A.4](https://arxiv.org/html/2609.02991v2#A1.T4). The [EXAMM‑13 comparison](../../16-EXAMM-13/Table5/README.md) applied a litter checkpoint to Sand without a Sand fit. The gain over 13 includes changes in architecture, data and training.

| Dataset | Test scenes | EXAMM‑13 | TRACE | EXAMM‑14 | Lower error than TRACE | Relative gain vs TRACE |
|---|---:|---:|---:|---:|---:|---:|
| 2D | 30 | 0.24014 | 0.09326 | 0.13669 | 3 / 30 | −46.56% |
| 3D | 100 | 0.19890 | 0.09891 | 0.09559 | 48 / 100 | +3.36% |

For every state we compute the root mean square of Euclidean position error over all particle IDs. We include the exact starting position and average across 301 states, then weight scenes equally. Units are normalized dataset coordinates. The [audit](Evaluate.py) checks scene and particle counts, checkpoint selection and the relation to the 300-future-state metric. A paired scene bootstrap with 20,000 resamples placed the 3D gain between −1.88% and +8.41% and the 2D gain between −63.41% and −32.23% at the descriptive 95% level. This accounts for scene variability only. The test split has been used for earlier SIFT comparisons. The data do not establish superiority or a 30% advantage.

| Diagnostic | 2D | 3D |
|---|---:|---:|
| Final position RMSE | 0.17214 | 0.10921 |
| Mean depth among overlapping pairs, % of diameter | 6.73% | 1.47% |
| Mean energy discrepancy, % of reference peak | 7.10% | 4.99% |
| Recorded centre excursions beyond tolerance | 0 | 0 |
| GPU ms per prediction | 0.0757 | 0.2394 |
| Wall ms per prediction | 0.0783 | 0.2534 |

Overlap uses every predicted frame on test, averages depth over overlapping pairs at each step, records zero for empty sets and then averages over steps and scenes. Tests use diameters 0.0072 and 0.0136. The training search samples fewer frames for this statistic. The 3D overlap still exceeds the 1% target. Energy error uses absolute differences in summed squared displacement at each step, normalized by the largest reference value in the trajectory. Equal point masses and fixed intervals cancel. An excursion counts a centre more than 0.00001 beyond a wall. Neither test measures collisions between samples.

One RTX 5070 Ti ran these D3D11 rollouts. The device stayed open per dimension. Each solver warmed up before measurement. GPU queries surround dispatches. Wall time includes reset, upload, all predictions and blocking readback. Scoring and file export come afterward. These are single-pass timings on a shared machine. GPU work during exploratory runs could affect selection. No direct speed comparison to the authors’ RTX 4090 or the full litter scene follows from these numbers.

## Model and optimization

[Emit.py](Emit.py) exports the 31-node sparse tanh graph of the [432-update litter fit](../../16-EXAMM-13/Train/Duration/README.md). Its two delayed connections carry states 8 and 22 between predictions. The embedded EXAMM topology and core weights stay fixed. This experiment evolves the new readout and exchange count. It does not perform another upstream EXACT topology search.

The [shader](Sand.hlsl) expresses displacement in diameters. It builds a spatial hash, aggregates radial and relative-motion features, then evaluates the recurrent graph and a learned scalar gate. A linear motion path and a fitted vertical offset handle coherent movement. The offset starts from the median second difference along Y over early training windows. The decoder combines direction vectors, relative motion, hinge functions of separation and signed wall distances, and the recurrent gate. One to three additional message exchanges rebuild neighbours at predicted positions. The last exchange publishes the new displacement and position. Spatial indexing, normalization, feature and basis calculations and integration are explicit. There is no MPM update, hard post-step overlap projection or test-position correction. These architectural choices differ from [TRACE §2.6](https://arxiv.org/html/2609.02991v2#S2.SS6).

1. [Fit.py](Fit.py) uses two seeds, 14011 and 14029, per dimension. Each runs nine generations with six candidates and training windows increasing from 96 to 300 predictions. Each batch uses the same scene IDs for every candidate. The top two survive. Seven candidates including initialization are scored against every validation scene. [2D search](Results/Initial/D2/Candidates.csv) · [3D search](Results/Initial/D3/Candidates.csv)
2. [Refine.py](Refine.py) starts from the selected initial candidate and the original initialization. Each of 20 generations evaluates eight candidates on five training scenes at 300 steps. The training winner runs on all validation scenes. The minimum validation score including generation zero selects the checkpoint. Training and validation use 48 and 12 scenes for 2D, 20 and 6 for 3D. [2D history](Results/Refine/D2/Candidates.csv) · [3D history](Results/Refine/D3/Candidates.csv)
3. Both [2D](Results/Refine/D2/Selected.json) and [3D](Results/Refine/D3/Selected.json) checkpoints are written before test loading. The dashboard counts 1,600 training forecasts, 360 validation forecasts and 130 tests during refinement. These 2,090 forecasts took about 153 seconds. Data preparation and the initial search are excluded.

The minimized score is mean trajectory RMSE plus 0.12 times final RMSE, 0.14 times normalized energy discrepancy, 0.07 times relative overlap depth, 0.16 times capped out-of-domain events per point, 0.035 times capped final energy and 0.004 times capped median GPU milliseconds. The final energy ratio and excursion penalty are capped at 1 and device time at 0.75 ms. The readout vector reserves its last slot. Recordings and dashboard selections never update the network.

## Replay quality and cost

The first run had already started when the viewer was added. [Preview.py](Preview.py) replayed the 21 saved validation checkpoints per dimension on the original GPU kernels after selection. Accumulation order can change, so these are illustrative replays. Future runs capture validation scene 1 directly from the forecast already copied to host memory. An atomic file handoff gives a lower-priority CPU process a complete trajectory. It packs stable point IDs every fifth frame into 10-bit display coordinates. The stored reference and forecast share the initial state and ID selection. The display uses all 1,791 2D points and 1,900 of 11,614 3D points. Scoring uses the full unquantized trajectory. The dashboard needs no network or server.

The renderer never issues training GPU dispatches. CPU scheduling, file writes and browser drawing still consume resources. For controlled timing, use `-NoPreviews` with the dashboard closed and replay the selected weights afterward. This matters because measured GPU time contributes to selection.

## Reproduce

Use PowerShell, Windows D3D11, LLVM-MinGW, Python 3.11+ and NumPy. Prepare the [training and validation files](../Data/README.md) and extract the original test files through [Inputs.py](../../16-EXAMM-13/Table5/Inputs.py) as in the [previous protocol](../../16-EXAMM-13/Table5/README.md). Reuse existing files where possible. The work directory must be new.

~~~powershell
./Run.ps1 -Data D:/Sand14 -Test D:/TestBins -Work D:/Run14
python.exe -B Evaluate.py D:/Run14
~~~

[Run.ps1](Run.ps1) compiles the two dimension-specific kernels, trains and evaluates, with the dashboard under `D:/Run14/Dashboard`. For the recorded experiment, `python.exe -B Evaluate.py` rebuilds the summary from the checked-in outputs. [Runner.cpp](Runner.cpp) shares the earlier D3D11 allocator and input reader. The two shader slots called Grid and Points are bound to Index and Exchange by [Compile.cpp](Compile.cpp). The runner never dispatches the teacher solver.

## Scaling up

[TRACE Appendix A](https://arxiv.org/html/2609.02991v2#A1.T2) describes 1,000 training trajectories per dimension, a one-step acceleration fit and longer rollout training. The reported duration is approximately one day per model, using one 4090 for 2D and four in parallel for 3D. A 96-hour single-GPU run would match the nominal GPU-hours of the 3D run. It would not match the hardware or amount of learning.

The next experiment should stream the training splits in bounded shards, use independent seeds, train the recurrent core as well as the readout and reserve validation for checkpoint selection. Compare one-, six- and 24-hour budgets before extending to 96 hours. Log completed particle-steps, validation RMSE, overlap, energy, inference latency and peak memory. Measure on the same GPU without playback. A larger training run has not been started.
