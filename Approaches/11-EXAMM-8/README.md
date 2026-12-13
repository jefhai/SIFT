# 11 · EXAMM - 8

**Press F1 in the menu** to run this experimental scene. It uses a shared neural network to predict individual grain motion. Every grain passes through a learned activity classifier at 120 Hz. The classifier can decide that the displacement is zero. Otherwise an evolved recurrent network and a trained motion head decide how far and in what direction the grain moves.

[EXAMM - 7 audit](Audit/README.md) · [Training recipes](Train/README.md) · [All solver measurements](../../Documentation/Media/Solvers/README.md) · [Sand transfer](Paper/README.md) · [Application check](Results/player.csv)

## What improved and what failed

On a fixed 12-slat stroke, EXAMM - 8 used **3.02 ms** per simulated frame on an RTX 5070 Ti. Grain GPU used **11.95 ms** and compact TRACE **24.69 ms**. This clears the 30% time reduction goal on that workload. Two learned steps cover the same simulated time as eight nominal baseline ticks. The measurement includes the spatial index and both network stages. The larger network can skip quiet grains. Neither the entire speed gain nor the accuracy can be credited to recurrent evolution alone.

![Three repeats per scene on the same bed](../../Documentation/Media/Solvers/Comparison.svg)

**The accuracy goal failed.** Average severe overlaps at the end of the dig were 94,630 pairs, versus 138,075 for Grain and less than one for compact TRACE. After the tip, EXAMM - 8 retained 18,812 pairs and 9,370 grains intruded into the tray by more than 1 µm. The other scenes resolved almost all severe overlap. Height at lift measures material motion and includes grains in flight. There is no measured real-world lift target. The first 17 frames of the undisturbed bed match the seed at the measured checkpoints.

The [frozen Sand tests](Paper/README.md) scored **0.2894** mean rollout RMSE in 2D and **0.2061** in 3D. [TRACE v2, Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2#A1) reports **0.0933** and **0.0989**. The compact TRACE DLL and published TRACE are distinct comparisons. This zero-shot transfer uses a litter model trained at 120 Hz on data recorded at 400 Hz in Sand. One model transition per record mismatches elapsed time. These results do not establish a limit on a model trained with the correct timestep.

## Why change the prediction target?

The [training audit](Audit/README.md) found that even ideal predictions inside EXAMM - 7's output limits would leave 95.91% of its measured pair impulse error. On multi-contact grain intervals, 92.46% of gross contact impulse cancelled in aggregate. Representing each large force accurately is difficult when their sum must keep the grain still. EXAMM - 8 predicts the net displacement directly.

1. [EXAMM8.cpp](EXAMM8.cpp) queues a fresh scene and batches nominal 480 Hz ticks into intervals of four. Unity supplies poses, controls and rendering. The DLL owns all 1,850,398 positions, radii, displacement histories and learned states.
2. [Contacts.hlsl](Contacts.hlsl) indexes the current grains, measures surface geometry and collects recent motion in nearby 4 mm cells. The [learned gate](Gate/README.md) classifies every grain. A zero decision leaves its position unchanged and clears motion and history. It can miss unsupported grains and static compression.
3. For selected grains [Features.h](Features.h) measures two local distance bands, neighbour motion, density, radius and surface geometry. The nearest surface includes the tray, slats, back and tapered rails. Relative displacements, direction averages, world up and surface motion form eight vector channels. Twenty scalar inputs enter the [EXAMM core](Evolution/README.md). Two activations persist per active grain, a previous gap feature and a recurrent hidden value.
4. The [jointly tuned model](Train/motion.json) combines transformed inputs and the eight evolved outputs through hidden layers of width 24 and 16. It learns eight vector coefficients plus a second binary movement decision. The output activation bounds each axis. The [generated network](Motion.hlsl) returns millimetres. The shader adds just that displacement to position, converting to metres. No separate force law, gravity increment, friction rule, wall projection, overlap repair or velocity damping runs in the simulator. The model does not explicitly track spin or enforce conservation of energy or momentum.

The training teacher is a numerical approximation. The simulator never consults that teacher. The DLL has no analytical backup path. Native geometry, aggregation and vector bases still impose structure on what it can learn.

## How the model was selected

Each candidate below was screened once on the development stroke. Only the selected **Constraints** row went on to the separate three-repeat timing comparison. Small run-to-run differences are expected. “All nodes” evaluated the Fit motion network without its preliminary classifier. The other rows used the same frozen classifier. The overlap statistic counts unordered pairs deeper than half the sum of radii.

| Candidate | GPU ms | Dig pairs | Above 75 mm at lift | Pairs after tip | Tray intrusions after tip |
|---|---:|---:|---:|---:|---:|
| All nodes | 25.14 | 139,199 | 7,124 | 78,619 | 5,422 |
| Fit | 3.55 | 116,875 | 7,075 | 54,210 | 1,699 |
| Recover | 6.20 | 95,856 | 4,456 | 66,598 | 42,886 |
| **Constraints** | **2.92** | **94,465** | **7,800** | **18,719** | **9,393** |
| Packed | 5.30 | 77,140 | 5,431 | 69,360 | 10,791 |

[Screening data and validation traces](Results/Training) · [Held-out window metrics](Results/heldout.csv)

We chose Constraints because it left the fewest severe overlaps after the stroke, lifted material and kept grain centres above the floor at sampled frames. The tradeoff against Fit was more tray penetration and worse one-step prediction. Packed gave the lowest dig count but retained many compressed pairs after tipping. The choice was exploratory. The repeated stroke measures performance on the same development path.

On 21,946 held-out eight-step windows, mean displacement error was **0.22458 mm** for Constraints and **0.29548 mm** for repeating the last displacement. Fit reached 0.17955 mm. With the same Constraints weights and no recurrent history the error was 0.22468 mm. The tiny difference provides little evidence that memory itself improves accuracy. Blocking all eight evolved outputs increased error to 0.48874 mm. This ablation does not compare to a separately trained feedforward network. Each step receives observed neighbours and motion. The accumulated eight-step error is a sum of prediction errors on those observations, not an autonomous rollout.

**Next experiment.** Train through successive predicted positions, rebuilding the neighbourhood after each prediction. Give the activity classifier local packing and support observations so a stationary but unsupported grain can restart. Evaluate on unseen beds and tools, with separate physical measurements of lift and drainage. Include a matched feedforward control and train a separate Sand model at the dataset interval. Keep overlap and wall penalties in training.

## Build and validate

Run `./Tools/Build-EXAMM8.ps1 -Compiler clang++.exe` from the Sift root. Rebuild the Windows simulator as described in [Development](../../Documentation/Development.md). [The WARP test](Check/Parity.md) compares 8,192 neural steps to PyTorch. [The application check](Check/Player.cjs) reads a completed `-sift-check` log. [Trial and quality instructions](../../Documentation/Media/Solvers/README.md) cover the ten DLLs on the same bed.
