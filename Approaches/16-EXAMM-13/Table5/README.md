# EXAMM-13 on the TRACE Sand benchmark

**The frozen litter model did not match TRACE’s Sand accuracy.** Its mean trajectory error was 2.59 times the published error in 2D and 2.00 times in 3D on the primary scene IDs. EXAMM-13 ran faster than our reconstructed MPM solver. The size of that speedup depended strongly on device warmup and measurement order.

[Generated report](Results/Report.md) · [Individual scenes](Results/scenes.csv) · [Passes](Results/passes.csv) · [Input manifest](inputs.csv) · [Training duration experiment](../Train/Duration/README.md)

## Table 5 comparison

These are **two separate comparisons**. Each speedup uses the MPM implementation in its own study. The first four rows reproduce the supplied values from [TRACE Table 5](https://arxiv.org/html/2609.02991v2#S4.T5). The last four use SIFT’s synchronized wall clock on an RTX 5070 Ti. The authors’ MPM timing configuration is unverified, so the absolute times cannot establish a cross-study speedup.

| Dataset | Study and GPU | Method | ms/frame ↓ | s/300 frames ↓ | Speedup over respective MPM ↑ |
|---|---|---|---:|---:|---:|
| 2D-Sand | Paper · 4090 | MPM | 146.22 ± 2.91 | 43.87 ± 0.87 | 1.00× |
| 2D-Sand | Paper · 4090 | TRACE | 12.01 ± 0.61 | 3.60 ± 0.18 | 12.19 ± 0.71× |
| 3D-Sand | Paper · 4090 | MPM | 957.31 ± 30.21 | 287.19 ± 9.06 | 1.00× |
| 3D-Sand | Paper · 4090 | TRACE | 107.63 ± 53.75 | 32.29 ± 16.13 | 8.90 ± 4.47× |
| 2D-Sand | SIFT · 5070 Ti | Reconstructed MPM | 1.1836 ± 0.0204 | 0.3551 ± 0.0061 | 1.00× |
| 2D-Sand | SIFT · 5070 Ti | EXAMM-13 | 0.3982 ± 0.0035 | 0.1195 ± 0.0011 | 2.973 ± 0.053× |
| 3D-Sand | SIFT · 5070 Ti | Reconstructed MPM | 1.8185 ± 0.6034 | 0.5456 ± 0.1810 | 1.00× |
| 3D-Sand | SIFT · 5070 Ti | EXAMM-13 | 0.4760 ± 0.0020 | 0.1428 ± 0.0006 | 3.822 ± 1.275× |

![Sequential timing and trajectory accuracy for the primary cohort](Results/Timing.svg)

### Why warmup matters

The five sequential passes start each trajectory on a newly created D3D11 device, after two separate warmup scenes. MPM’s mean 3D frame cost changed from 2.972 ms in pass one to 1.414 ms in pass five. We therefore repeated the test in two ways. Both checks interleave methods within the same scene. The second runs three extra untimed predictions on **each solver’s own device**, synchronizes and resets state. This better approximates an already initialized model. Each check has only one measured pass and the two checks ran at different times.

| Check | Split | MPM ms/frame | EXAMM-13 ms/frame | EXAMM-13 s/trajectory | Ratio |
|---|---|---:|---:|---:|---:|
| [Interleaved](Results/paired.csv) | 2D · 28 | 0.5285 | 0.3977 | 0.1193 | 1.329× |
| Interleaved | 3D · 98 | 1.4121 | 0.4761 | 0.1428 | 2.966× |
| [Interleaved with device warmup](Results/warm.csv) | 2D · 28 | 0.4820 | 0.0791 | 0.0237 | 6.091× |
| Interleaved with device warmup | 3D · 98 | 1.3257 | 0.1662 | 0.0499 | 7.976× |

EXAMM-13 GPU timestamps averaged 0.0748 ms in 2D and 0.1512 ms in 3D in both checks. Most of the wall-time difference therefore falls outside the GPU dispatch interval. Small changes in 2D RMSE across repeats are visible in the [report](Results/Report.md). This experiment did not isolate the source of every timing or numerical variation. The paired checks and five-pass run remain separate.

### Trajectory accuracy

The two local rollouts use the same point IDs, initial positions, velocities and elapsed simulation time. The scoring target is the archived MPM trajectory. Published TRACE values come from [Table A.3](https://arxiv.org/html/2609.02991v2#A1.T3) and [Table A.4](https://arxiv.org/html/2609.02991v2#A1.T4). We did not time the authors’ network on this system.

| Split | Local MPM RMSE ↓ | TRACE RMSE ↓ | EXAMM-13 RMSE ↓ | Change vs TRACE |
|---|---:|---:|---:|---:|
| 2D · primary 28 | 0.03818 | 0.09313 | 0.24138 | +159.18% |
| 3D · primary 98 | 0.02460 | 0.09940 | 0.19927 | +100.47% |
| 2D · all 30 | 0.03820 | 0.09326 | 0.24014 | +157.49% |
| 3D · all 100 | 0.02434 | 0.09891 | 0.19890 | +101.10% |

These errors use normalized dataset coordinates. Neither local method produced a recorded centre outside the box beyond tolerance. Staying within the box is insufficient to reproduce the motion of the particles. The model’s current fit emphasizes much smaller grains on moving supports. The [duration experiment](../Train/Duration/README.md) tests what additional updates accomplish on that task. A Sand accuracy study needs separate Sand training, validation and testing.

## How the paper measures MPM

The material point method (MPM) carries material state on moving points. Each short step transfers mass and momentum to a grid, applies stresses, gravity and boundary conditions, then interpolates the grid update back to the points. Repeating those steps between output frames is a major part of the cost. The [original GNS study, §4.1](https://arxiv.org/pdf/2002.09405#page=4) identifies Taichi-MPM for its Sand data. That establishes where the reference trajectories came from. The timing of generating those data is a separate question.

[TRACE v2, §§3–4 and Table 5](https://arxiv.org/html/2609.02991v2#S4.T5) reports warmup, device synchronization, single-precision evaluation and one 4090 per timed run. The [published timing script](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/scripts/time_inference.py) loads 2D neural checkpoints, warms up on two scenes and synchronizes before and after each rollout. By default it repeats the remaining scenes five times and reports the population standard deviation of pass means. The [rollout code](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/common/render.py) constructs the initial motion from two positions.

We could not verify the timed MPM implementation, grid, material parameters or number of microsteps from the paper and [released repository at this revision](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/tree/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a). The script also leaves the 3D timing population uncertain. The authors discuss scene-to-scene variation in 3D. The local report provides both across-scene and across-pass variation. Dividing the paper’s MPM milliseconds by local inference milliseconds would mix implementations, hardware and measurement boundaries.

## Local protocol

- **Input.** [Inputs.py](Inputs.py) checks full test-file hashes, metadata and the [130 scene digests](inputs.csv). There are 30 2D scenes with 212–1,971 points each and 100 3D scenes with 4,975–19,762. Each extracted sample contains the first 302 positions per point at 2.5 ms intervals. This workload has no scoop, interactive sphere, rendering or 1.85 million-grain bed.
- **Forecast.** Both solvers start from position 1 and velocity `(x[1] - x[0]) / 0.0025`. They predict positions 2–301 without access to future reference positions. The elapsed physical time is 0.75 s. Only the scoring code uses those 300 targets. No weights were fitted to these tests for this experiment.
- **Reconstructed MPM.** The [SIFT MPM compute shader](../../09-EXAMM-6/Sand.hlsl) with `UNIT_RESPONSE` disables learned wall gains. It uses quadratic transfer, a pressure-dependent sand yield rule, gravity of −9.81 along Y, grid resolutions 80² and 36³ plus guard cells, and friction coefficients 0.2 and 0.5. Each output takes 25 steps of 0.1 ms. These are local choices. Initial deformation and other missing material state must be approximated from the available data.
- **EXAMM-13.** [Network.h](Network.h) dispatches the [frozen player kernels](../Contacts.hlsl) with a [closed Sand domain](Domain.hlsl). The widths are 0.8 and 0.6. Point radii are 0.0036 and 0.0068. Search distances are 0.015 and 0.025 with radius-aware edge search and the original learned cutoffs. The 2D run suppresses out-of-plane motion. Both dimensions use the existing routing, recurrent state, displacement head and two contact exchanges. The 400 Hz litter network has no new Sand fit or MPM fallback. It operates outside its original range of particle sizes and velocities.
- **Clocks.** [Measure.cpp](Measure.cpp) preallocates and synchronizes, then measures reset and upload through blocking readback and host copy of every predicted position. File I/O, seed preparation, solver construction, scoring and visualization are excluded. GPU timestamps cover just the dispatch interval. Dividing the wall interval by 300 yields the reported frame time. Raw timing data include warmup observations with pass number zero.
- **Sampling.** The main run measures MPM 2D, MPM 3D, EXAMM-13 2D and EXAMM-13 3D in that order. Each block has two warmups and five passes. Each pass ends with separate measured runs on IDs 1 and 2 for the full-split results. The primary estimates exclude those IDs, applying the public 2D timing convention to 3D as a stated assumption. The [paired check](Paired.cpp) repeats all scenes once with the methods adjacent and the starting method alternating per ID. No timing outliers are discarded.
- **Error.** At each output we take the root mean squared Euclidean distance between predicted and recorded positions across point IDs. We then average over time and equally over scenes. The seeded metric includes the initial exact position, matching the 301-state comparison. The report also gives future-only error and counts predicted centres outside any wall by more than 0.00001 in dataset units. The [published per-scene values](../../14-EXAMM-11/Authors/Results/appendix.csv) are rounded.

## Reproduce

From this folder, Python 3.10 or newer can rebuild the tables and graph from the checked-in [raw timing files](Runs) using the standard library.

~~~powershell
python.exe -B Report.py Runs ./Recomputed
~~~

For fresh timings on Windows use an idle D3D11 GPU, LLVM-MinGW, PowerShell and Python with NumPy. Download only the two test files and their metadata using the [public dataset commands](../../09-EXAMM-6/Paper/README.md). Put `Sand.tfrecord`, `Sand.json`, `Sand-3D.tfrecord` and `Sand-3D.json` together in the input folder. Choose a new work directory outside the repository.

~~~powershell
./Run.ps1 -InputData D:/SandInput -Work D:/SandRun01 -Compiler clang++.exe
~~~

[Run.ps1](Run.ps1) verifies inputs, compiles both methods, runs the sequential and both paired passes, and regenerates the report. The binary inputs and intermediate seed files stay in the work directory. The player build does not use these Sand shaders.
