# 12 · EXAMM - 9

Choose **F2** on the SIFT menu. [EXAMM9.cpp](EXAMM9.cpp) owns the simulated state of 1,850,398 grains. The scene uses the same initial positions, radii, total mass and scoop controls as the other full-bed scenes. Unity displays the native output and supplies tool poses. The network runs on Direct3D 11.

**The new contact layers sharply reduced severe overlap relative to EXAMM - 8, at a substantial cost in GPU time.** The 30% accuracy goal against published TRACE remains open. This experiment also found a measurable difference between the solvers in how motion travels through a loaded scoop. A physical reference is still missing.

[Network and training](Train/README.md) · [Data](Data/README.md) · [Evolution](Evolution/README.md) · [Shake study](Shake/Mechanism.md) · [Sand transfer](Paper/README.md) · [All GPU solvers](../../Documentation/Media/AllSolvers/README.md)

## Full bed

Three runs of the same 184-frame scoop stroke on a GeForce RTX 5070 Ti. GPU timestamps measure the complete solver callback including buffer copy. Counts below are means. The full-bed stroke also informed [candidate selection](Train/README.md). It measures behaviour on a familiar workload.

| Solver | GPU ms per frame | Severe pairs at 74 | Grains above 75 mm at 101 | Severe pairs at 184 | Tray intrusions at 184 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Grain GPU | 12.41 | 138,127.7 | 26,645 | 3 | 0 |
| Compact TRACE | 25.62 | 0 | 8,584 | 0 | 0 |
| EXAMM - 8 | 3.12 | 94,748.7 | 7,805.7 | 18,880 | 9,364.3 |
| EXAMM - 9 | 15.56 | 7,253 | 4,551.3 | 2.33 | 0 |

Version 9 used 39.25% less GPU time than compact TRACE and 25.38% more than Grain GPU. The CPU interval through query completion fell by only 17.9% versus compact TRACE. The counts at the end were 4, 1 and 2 severe pairs. The target of **fewer than one** requires zero on an individual run. At the lift checkpoint version 9 moved far fewer grains above the threshold. A lower overlap count can partly reflect how little material a solver moves.

### Watch the whole stroke

A severe pair is one unordered pair with centre separation less than half the sum of the radii. Counts can exceed the number of grains. The seed has 3,883,990 ordinary overlaps and zero severe pairs. Tray intrusion counts use a separate 1 µm threshold. Neither metric detects all possible scoop penetrations.

![Severe overlaps and elevation through the 184-frame stroke](Results/Stroke.svg)

One separate run per solver sampled every 1/120 s. Splitting commands at each midpoint changes floating-point order and can change the resulting path. In particular, the last row here is independent of the three timing runs. Sampling cannot rule out events inside finer substeps.

| Solver | Peak severe pairs | Steps with any, out of 368 | Final pairs | Peak tray intrusions |
| --- | ---: | ---: | ---: | ---: |
| Grain GPU | 309,812 | 314 | 6 | 0 |
| Compact TRACE | 229 | 43 | 0 | 0 |
| EXAMM - 8 | 131,732 | 315 | 18,761 | 9,403 |
| EXAMM - 9 | 7,776 | 313 | 7 | 0 |

Compact TRACE reached 229 severe pairs at frame 42 even though it had none at the usual sweep-end and after-tip checkpoints. The EXAMM - 9 peak was at frame 76.5. Its worst pair overlapped by 99% of the summed radii. The GPU path still needs better control of localized compression.

[Per-step audit](Results/dense.csv) · [Peaks and means](Results/peaks.csv) · [Independent CPU checks](Check/Methods.md) · [Raw runs](../../Documentation/Media/AllSolvers/runs.csv)

## Motion through neighbouring grains

A [mirrored horizontal pulse](Shake/Transmission.md) examined grains that remained at least 5 mm clear of the tool under the geometric screen. At 100 ms the same 6,354 IDs in the 12-slat test had mean signed lateral responses of 0.0184 mm in Grain GPU, 0.0579 mm in compact TRACE and 0.0074 mm in EXAMM - 9. The latter two had zero median. A minority can account for much of the motion.

![Matched grains under opposing horizontal pulses](Shake/Transmission.svg)

The [equal-load test](Shake/README.md) then started each solver with 44.97 g. With 21 slats, version 9 retained 60.12% after shaking and settling, compared with 29.95% for Grain GPU and 32.37% for compact TRACE. Its 12-slat load emptied completely. The segment test flagged four possible bar crossings with 12 slats and two with 21. No such crossings were flagged for the other two solvers. Frame samples do not resolve the complete contact path. [A separate intervention](Shake/Reference/Transfer/README.md) traces actual force paths in small CPU piles.

## Network

~~~mermaid
flowchart TD
    P["1,850,398 grains · current positions and previous motion"] --> G["Refresh neighbourhoods and observe surfaces"]
    G --> A["Learned activity classifier"]
    A -->|active| E["20 scalars → evolved recurrent graph"]
    H["3 recurrent values per grain"] --> E
    E --> H
    E --> D["28 → 24 → 16 → 9 decoder"]
    V["8 vector observations"] --> D
    D -->|moving| R["Propose displacement"]
    R --> M["Rebuild latent neighbours · aggregate learned pair and surface messages"]
    M -->|three rounds total| M
    M --> F["Publish learned displacement at 120 Hz"]
    A -->|inactive| Q["Stay visible to neighbours with zero displacement"]
    D -->|quiet| Q
    Q --> P
    F --> P
~~~

One shared set of weights serves every grain. EXAMM evolves the recurrent core. The decoder and radial message layers use gradient training. History belongs to the grain, whereas [published TRACE](https://arxiv.org/html/2609.02991v2) keys its memory to contacts. The radial networks learn a strongly constrained form of repulsion. Their geometry, receptive field and neighbour selection are designed. No separate gravity integration, collision impulse, overlap repair or friction update follows the neural computation.

The search trained 7,200 proposals across eight seeds. The [1,000 indexed scenes](Data/Inputs) include independent 3D packings, wall contacts, perforated surfaces, lifting and pushing. Of 11,059,200 training transitions, 5,734,400 entered the 32-step window tensor. A small subset determined topology, then all training windows entered motion fitting. We also reused synthetic panel examples from Grain GPU. No full moving scoop was used as a training example. The same scoop path was used repeatedly for development checks.

## Independent small-scene tests

The [locked 100 scenes](Results/test.csv) use new initial conditions from the same generator. We gave each network the first two positions, then predicted 95 steps with fresh neighbours, no reference feedback and no coarse deployment prefilter. Both networks keep the learned decoder's movement decision. These are offline dense model tests, separate from DLL timing.

| Model at step 95 | Mean position RMSE, mm | Severe pairs per scene | Grains intersecting a boundary over 1 µm per scene |
| --- | ---: | ---: | ---: |
| EXAMM - 8 | 5.698 | 2.23 | 39.05 |
| EXAMM - 9 | 5.275 | 0 | 17.97 |
| Version 9 with memory reset every step | 5.370 | 0 | 18.11 |
| Version 9 with exchange layers removed | 6.004 | 27.31 | 108.56 |

Position RMSE is the square root of mean squared 3D distance within each scene, averaged across scenes. Version 9 improved 79 of 100. The paired mean reduction was 0.423 mm (7.43%), with a 95% bootstrap interval of 0.312–0.537 mm from 10,000 whole-scene resamples. In the lift family only three of ten improved. Mean count of centres inside a boundary actually rose from 0.04 to 0.30. These patch boundaries include the moving panels. At the last step removing exchanges gave a smaller step error but greater accumulated position error. This is why we measure both.

[Paired results by family](Results/paired.csv) · [Recorded-input proposal errors](Results/one-step.csv) · [Rollout implementation](Train/Test.py) · [Replay and ablation](Check/Heldout.py)

## How far from TRACE?

On 300-step [Sand transfer](Paper/README.md), mean position RMSE was **0.281822 in 2D and 0.192427 in 3D**. Published TRACE reports 0.0933 and 0.0989. Our 120 Hz update was used once per 400 Hz reference interval. The 3D median peak kinetic energy ratio rose to 7.92, and 555,839 of 996,690 predicted tracks had identical coordinates on the last two steps. Transfer still fails on excess energy and premature rest.

For the next experiment, train at the reference interval of 2.5 ms and separately retain the 120 Hz litter task. Evaluate identical seeds and time horizons. Compare DEM-only, MPM-only and mixed training under equal budgets. Include signed pulse response and energy loss over time in the validation criteria. Keep new material batches and unpublished drive histories blind until the weights are frozen.

## Reproduction

- [Build and train](Train/README.md) or use the packaged DLL. [Software shader checks](Check/Parity.md) cover 51,200 predictions.
- [Benchmark the full bed](Check/Methods.md) and [regenerate the eleven-solver chart](../../Documentation/Media/AllSolvers/README.md). Run `python Check/Timeline.py` here to redraw the 120 Hz chart from its archive.
- [Repeat the shake](Shake/README.md) and [Sand tests](Paper/README.md). [Player measurements](Results/player.csv) record startup, lift, tipping, reset and fresh reload.
