# 03 · EXAMM

The current GPU kernels use [tapered scoop contacts and bounded support](../../Research/ScoopWalls/Regression.md). Earlier measurements below describe the original build at `aaa92d75`.

Choose **EXAMM** in Sift or press **Enter** in the menu. This scene loads **EXAMM.dll** and its own bed and kernels. Use **Esc** to switch to the earlier approaches. Re-entering EXAMM creates a fresh bed, observation queue and recurrent state. Model revisions belong to this approach.

**What EXAMM controls.** A network evolved with [EXAMM](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) forecasts how quickly the amount of litter in the scoop region will change. Its forecast determines when the GPU spends additional work resolving grain contacts. Every one of the **1,850,398** particles has its own persistent position, radius, velocity and sleep state. The network cannot set particle positions, remove mass, decide which grains pass through the slats or skip the main physics solve.

## Reading the scene

- **Zone** shows the last observed mass inside a 106 × 42 × 128 mm volume aligned with the basket. It includes bed material while digging, and grains falling through the slots. It is an occupancy measurement. A load cell on the handle would measure something different.
- **+100 ms** forecasts that same volume six samples after the displayed observation. All times refer to simulated time. Heavy loads can slow the simulation.
- **Local passes** shows the extra projections requested per eight physics steps. At rest before the first movement the bed sleeps and the readings start at zero.

## From a recording to a solver

The [resting contact study](ContactLab/resting/README.md) trained six new EXAMM populations on contacts under load. Predicting stiffness stabilized normal support. A stored tangential spring with bounded learned damping also held a grain between vertical plates. [Explore how each layer carries the weight above it](ContactLab/resting/results/Comparison.html). These microsecond contact experiments remain separate from the deployed solver.

The [fitness study](ContactLab/fitness/README.md) compares EXAMM searches that rank by force error alone with searches that also penalize errors in energy, penetration and collision outcomes, plus measured GPU cost. The [offline report](ContactLab/fitness/results/Comparison.html) shows which networks survived selection and whether the winners settled under load.

**Individual contacts.** The [TRACE-inspired study](ContactLab/README.md) tests two evolved recurrent force models against a fixed GRU and an analytical law. [Explore contact histories and collision energy](ContactLab/Comparison.html). The study found useful memory but also unphysical energy gains. The force models remain in this approach's research folder.

[Wang et al., sections 3.3–3.4](https://link.springer.com/article/10.1007/s11831-024-10199-z) discuss learning particle contact responses and motion. We chose a smaller prediction problem for this experiment. An aggregate time series needs one recurrent state per scoop. Learning individual particle interactions would require neighbour data, boundary geometry and additional stability tests.

The [training project](../../Research/EXAMM-pilot/README.md) uses a separate, unchanged checkout of EXACT. The GPU recordings use the original [Grain](../02-Grain/README.md) solver. All 48 recorded strokes used the same initial packing. The first absolute-occupancy network struggled with new motions. The [second search](../../Research/EXAMM-pilot/v2/README.md) trained on 30 whole strokes, selected a winner using six validation strokes, then scored four blind strokes, six challenge strokes and two original test strokes. It predicts the change over six frames. Current occupancy plus that change gives the forecast, clamped to 0–800 g. The clamp is an engineering bound, not a measured capacity.

The winner of three searches was trial 2, genome 916. Searches took 26–31 seconds each on this PC. The [generated C++ model](Model.h) has 100 parameters, 568 bytes of state and no dependency on the training library in the simulator. Its raw predictions matched upstream on 4,092 evaluation pairs. Median batch-average CPU cost was 0.157 µs per observation, excluding GPU work, synchronization and rendering. Evolution runs offline. Most of the computation goes into grain motion and contact resolution.

| 100 ms forecasts from Grain data | Carry current value forward, MAE / RMSE | EXAMM display, MAE / RMSE |
|---|---:|---:|
| Four blind strokes | 20.10 / 41.32 g | 19.96 / 31.34 g |
| Six challenge strokes | 25.69 / 52.82 g | 26.79 / 40.89 g |
| Two original tests | 28.82 / 62.46 g | 21.46 / 36.27 g |

[Per-stroke errors](../../Research/EXAMM-pilot/v2/metrics.csv) show failures during vigorous shaking and repeated digging. Errors overlap in time, so 936 blind predictions represent only four independent motions. The [second model report](../../Research/EXAMM-pilot/v2/README.md) includes unclipped values, the first model and reproduction instructions. These are simulated labels. No real-litter calibration was performed.

## The runtime loop

1. [EXAMM.cpp](EXAMM.cpp) interpolates the scoop pose in 1/480 s steps. [Contacts.hlsl](Contacts.hlsl) predicts motion, rebuilds a linked spatial grid and resolves contact with grains, tray and scoop. All particles participate in the grid. Resting particles skip integration until contact or tool motion wakes them. For compression past 9% of the sum of radii, an extra separating velocity of up to 0.65 m/s enters the normal impulse before mass weighting and relaxation. The friction budget omits this extra term.
2. Every eight steps, [Assist.hlsl](Assist.hlsl) counts grain centres inside the volume in seven radius bins. The runtime transfers 28 bytes of counts per observation. See the [radius and mass calculation](../../Documentation/Measurements.md). A ring pairs each sample with its exact pose. Reads initially poll asynchronously. Once a sample is 16 steps old at the start of a batch, the render thread waits for the oldest copy to limit lag. Full-bed readbacks are for tests only.
3. The CPU advances the streaming network using slat count, height, forward position, pitch, their three motion rates and occupancy. The first sample, any discontinuity and a change in slat count reset its history. A nonfinite output falls back to measured occupancy. An empty high scoop moving upward or level disables extra work.
4. A predicted absolute change of over 35, 8 or 1 g requests four, two or one additional projection passes respectively per eight steps. Smaller changes request zero. These experimental cutoffs determine compute effort. Each pass rebuilds a local grid around the updated points with a 5 mm halo. It projects active overlaps in parallel, with inverse-mass weighting, caps correction at 0.30 mm and checks the tool and tray again. It leaves velocities unchanged and adds no simulation time. The implementation draws on the parallel projection discussion in [Macklin et al.](https://mmacklin.com/uppfrta_preprint.pdf#page=6).

## Native comparison

The [test](Benchmark.h) runs a 160-frame, 16-slat dig, sweep, lift and tip on an RTX 5070 Ti. All four policies use identical base contacts and model observations. The test synchronizes on the GPU counts for each eight-step interval. Timings exclude eight warm-up frames, rendering and CPU diagnostics. The simulator reads counts asynchronously. This comparison measures solver time and excludes rendering. Values are medians from [run 1](tests/policies.txt), [run 2](tests/policies2.txt) and [run 3](tests/policies3.txt).

| Extra contact policy | Total passes | Mean ms per 8 steps | p95 ms | Mean overlap | Deep pairs per 1,000 grains |
|---|---:|---:|---:|---:|---:|
| Disabled | 0 | 12.82 | 20.38 | 13.85% | 1,725 |
| Two per interval | 320 | 13.63 | 22.96 | 13.43% | 1,675 |
| **EXAMM** | **335** | **13.78** | **24.77** | **13.29%** | **1,660** |
| Four per interval | 640 | 14.15 | 24.74 | 13.30% | 1,659 |

At seven snapshots, the CPU reads all particles, verifies every indexed radius and position, and independently computes occupancy. The largest difference from the GPU count was 0.000030 g. The bed contained 8.357807 kg. Within the scoop region the test counts each overlapping pair once, including contacts across its boundary. Overlap equals penetration divided by the sum of the two radii, averaged only over intersecting pairs. A deep pair exceeds 10%. Several neighbours can overlap one grain, so the pair count can exceed 1,000 per 1,000 grains.

EXAMM used about 48% fewer extra passes than four fixed passes at similar overlap. Its small advantage over two fixed passes in overlap came with a small time cost. The predicted occupancy in the adaptive run had a median 21.45 g absolute error averaged across each stroke, versus 44.56 g for persistence. One repeated stroke gives limited evidence for other workloads. Parallel contact ordering can vary.

**Remaining compression is substantial.** In the adaptive run the 95th percentile for intersecting pairs was about 46%, and a few centres coincided. The baseline response also exhibits this problem. These results measure numerical penetration, not realism. The model trained on Grain trajectories faces different conditions as EXAMM's physics improves. Further work needs measured sieve distributions, several independent packings, discharge curves, rotating particles and a comparison of smaller steps with extra iterations, as motivated by [Small Steps in Physics Simulation](https://mmacklin.com/smallsteps.pdf). See the [research queue](../../TODO.md).

## Development record

The [initial trial](tests/first-benchmark.txt) used the original contact law with the first network and a motion gate. With extra passes disabled it had 3,748 deep pairs per 1,000 grains. The [higher bias and reduced damping trial](tests/second-benchmark.txt) was slow and increased compression. A [thresholded term](tests/third-benchmark.txt) restored the original shallow response. [Raising the deep contact term](tests/fourth-benchmark.txt) reduced penetration further. [Another increase](tests/fifth-benchmark.txt) caused a severe slowdown. The shipped law uses the fourth setting and includes a deterministic local separation direction for coincident centres. These were development experiments inside the same DLL. Use the four-policy comparison above to isolate scheduling.

From the Sift root, run `./Tools/Build-EXAMM.ps1 -Compiler clang++.exe -Check` with LLVM-MinGW. This rebuilds only this native approach. Follow the [Unity build steps](../../Documentation/Development.md) to refresh the simulator. The [application test](tests/player.txt) exercises all three DLLs and reloads EXAMM. The first EXAMM run reported 181 observations, zero dropped and 289 local passes at frame 184. The 175 bounded reads count requests using a blocking map flag, which can complete immediately if the data is ready.

To reproduce the trained header, follow [V2](../../Research/EXAMM-pilot/v2/README.md). Compare the generated header to this folder's Model.h before rebuilding. Keep previous model artifacts with their score reports and replace the deployed header only after testing.
