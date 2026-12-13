# EXAMM - 7 on the Sand test trajectories

These original plots follow the presentation of [TRACE v2, Figures 10, 11, 14 and 15](https://arxiv.org/html/2609.02991v2#S3.F10). The MPM rows show the recorded reference particle positions. Short and Long show predictions from the [frozen EXAMM - 7 Graph executable](../../../Approaches/10-EXAMM-7/Paper/README.md). The comparison uses the benchmark CPU solver. The figures contain no TRACE predictions, Unity frames or GPU timings from SIFT.

## Selection

Sort every trajectory by the mean over time of the root mean square Euclidean position error across particles. Use the two lowest and two highest scores in each dimension. Rankings come from the [30 two-dimensional runs](../../../Approaches/10-EXAMM-7/Results/Sand/Graph-2/trajectories.csv) and [100 three-dimensional runs](../../../Approaches/10-EXAMM-7/Results/Sand/Graph-3/trajectories.csv). The selected cases can differ from TRACE's examples because each solver is ranked independently.

| Figure | Dimension | Rank | Trajectory | Long RMSE | Short RMSE |
|---|---|---:|---:|---:|---:|
| [10](Figure10.png) | 2D | 1 | 28 | 0.07109 | 0.00468 |
| [10](Figure10.png) | 2D | 2 | 14 | 0.07140 | 0.00548 |
| [11](Figure11.png) | 2D | 29 | 3 | 0.26751 | 0.00792 |
| [11](Figure11.png) | 2D | 30 | 20 | 0.37434 | 0.00693 |
| [14](Figure14.png) | 3D | 1 | 23 | 0.07782 | — |
| [14](Figure14.png) | 3D | 2 | 90 | 0.09194 | — |
| [15](Figure15.png) | 3D | 99 | 56 | 0.32181 | — |
| [15](Figure15.png) | 3D | 100 | 5 | 0.33794 | — |

Long starts from two recorded states and advances 300 steps without another observation. Its score includes the zero-error second seed frame. Short independently initializes fifteen 20-step windows from two consecutive reference states per window. Its score includes only the 300 predictions. The 2D short row displays the **last prediction** of each selected window at positive times, before the next reset. The published short protocol covers only 2D.

## Reading the plots

Each column advances 60 recorded steps of 0.0025 s. Time zero is the second seed frame. Each particle keeps the colour of its height above the lower boundary at that instant. Height and RMSE use dataset coordinates. The domains have side lengths 0.8 in 2D and 0.6 in 3D. All particle identities are drawn, with fixed point sizes for visibility. Three-dimensional views use the same orthographic projection and draw the farthest particles first. Particles can hide one another.

Even low-error long runs show excess spreading, especially trajectory 23. In trajectory 20, the long prediction misses the reference ejection up the left wall. In 3D trajectories 56 and 5, many predicted particles move toward the ceiling or side wall before forming flatter deposits than the reference. These are deliberately extreme examples. See the [full results](../../../Approaches/10-EXAMM-7/Results/README.md) for aggregate performance.

## Reproduce

Start in the Sift root with the [official test files and original Graph build](../../../Approaches/10-EXAMM-7/Paper/README.md), Python with NumPy, and Node.js 24. Put the original executable in the path below or substitute its location. [Replay.py](Replay.py) verifies SHA-256 digests for both complete test files and the exact executable recorded in each summary. A different compiler build can change the binary digest. Every selected mean error must match its saved value to within 0.0000001. All eight long and four short replays passed. Two CPU workers generate the selected coordinates in a scratch directory. [Render.cjs](Render.cjs) uses Sharp for SVG typography and PNG export.

```powershell
$src = 'Documentation/Media/Trajectories'
$work = 'Checks/Publish/Trajectories'
python -B "$src/Replay.py" --data Checks/Examm6/paper-input --exe Checks/Examm7/Sand/Graph.exe --work $work
if ($LASTEXITCODE -ne 0) { throw 'Score verification failed' }
npm install --prefix $work sharp@0.35.5
$env:NODE_PATH = (Resolve-Path "$work/node_modules").Path
node "$src/Render.cjs" $work
```
