# EXAMM - 12 · Motion transfer and contact history

Press **F5** in the SIFT scene menu. The [native DLL and five kernels](../../Assets/StreamingAssets/Approaches/15-EXAMM-12) advance 1,850,398 grains at 400 Hz of simulated time. The interactive litter network and the offline Sand model are separate experiments. Their metrics describe different models and different workloads.

[Training](Train/README.md) · [Full-bed comparisons](../../Documentation/Media/Solvers12/README.md) · [Release and withdrawal](Air/Results/Report.md) · [Sand and TRACE](Sand/README.md) · [Build](../../Documentation/Development.md)

![Version 12 in the Windows player during the scoop lift](Results/Lift.png)

## What changed on the full bed

The earlier network often skipped a stationary grain before it could react to a moving neighbour. The new model evaluates a small recurrent network for a selected incoming contact independently of the main motion decoder. We retrained the evolved grain network and added a separate learned response to a moving neighbour below a newly unsupported grain.

| Same test bed and 184-frame stroke | EXAMM - 11 | EXAMM - 12 | Compact TRACE |
|---|---:|---:|---:|
| Mean GPU time per frame | 14.68 ms | 15.62 ms | 25.37 ms |
| Mean of within-run 95th percentiles | 28.56 ms | 28.77 ms | 37.70 ms |
| Mean GPU time during the sweep | 25.31 ms | 25.49 ms | 34.01 ms |
| Mean severe pairs after sweep | 823.67 | 79.00 | 0 |
| Mean centres above 75 mm at frame 101 | 14,438 | 15,853 | 8,581 |

[Three repetitions](../../Documentation/Media/Solvers12/runs.csv) met the 30% mean GPU reduction target against compact TRACE. P95 improved by 23.68% and the sweep by 25.04%. Version 12 took 6.42% more GPU time than version 11. Grain GPU was faster at 12.18 ms. Neither rendering nor input-to-display latency is in these timings. All timings come from one GPU. A severe pair overlaps by more than half its combined radii. The end-of-sweep drop of 90.4% versus version 11 still leaves more severe contacts than compact TRACE. The [dense comparison](../../Documentation/Media/Solvers12/peaks.csv) found an average of 23.62 severe pairs across 122 matched instants for version 12, compared with 94.67 for version 11 and 3.95 for compact TRACE. Version 12 had a nonzero count more often than version 11 (96 versus 48 instants). During the final 146 observations of the dense run the count stayed at one. Pair identities were not logged, so this cannot tell us whether the same pair remained stuck.

![Mean GPU and geometric checks for the packaged solvers](../../Documentation/Media/Solvers12/Comparison.svg)

## Which parts learn

~~~mermaid
flowchart TD
    A[Grain ID, pose, radius and last displacement] --> B[Spatial index and scheduled inspection]
    B --> C[Local geometry and weighted neighbourhood]
    C --> D[Trained EXAMM motion graph and decoder]
    C --> E[Highest weighted incoming lateral travel]
    E --> F[Match sender ID and previous update]
    F --> G[Four recurrent contact values]
    G --> H[Lateral travel vector and activity score]
    C --> I[Support and learned column response]
    D --> J[Select a motion proposal]
    H --> J
    I --> J
    J --> K[Two learned pair and surface exchanges]
    K --> L[Publish positions and retain history]
    L --> A
~~~

The [C++ code](EXAMM12.cpp) owns state and scheduling. The [shader](Contacts.hlsl) measures tray and tool geometry and runs learned kernels. A single set of weights is shared across grains. Unity renders and supplies user input. The earlier scenes and the authors’ separate TRACE implementation are unchanged.

- **Learned components** include recurrent grain weights, vector coefficients, incoming contact memory, a response to falling neighbours and radial message amplitudes. The selected population retained the original two-state grain topology after both mutations lost to the refit. The four-channel directed contact layer was trained separately.
- **Engineered components** include a 400 Hz clock, spatial indexing, relative vector bases, support tests, one tracked directed pair per receiver, branch selection and two exchange passes. A quiet grain can wait up to 16 ticks for periodic inspection. Active motion can wake it earlier. The prior motion scale, coefficient bounds and activation thresholds constrain the model. There is no added gravity, analytical collision impulse or post-network projection.
- **Remaining gaps** include explicit spin, more than one persistent sender per receiver, independent real-litter measurements and a single model tested on both the scoop and Sand. These experiments did not jointly train the entire application through a free-running differentiable bed. [Training](Train/README.md) describes which stages used recorded inputs and which used their own predictions.

### Did the incoming network run?

In [an instrumented GPU pass](Results/counts.csv), the new receiver was evaluated 2,443,384 times at the final physics update of each of the 184 frames. The same contact was present from the immediately preceding update 1,038,899 times. Of 507,415 accepted lateral responses, 437,838 occurred when the ordinary decoder was skipped and 180,868 started at zero prior travel. These are repeated events. They can refer to the same grain at many instants. The two subsets overlap. Later exchanges can still change the result. The [diagnostic host](Test/Counts.cpp) inserts counters into a private shader and never contributes to timing.

On the independent [pulse replay](Results/replay.json) the held-out branch reduced mean lateral vector error for 22,694 slow indirect examples from 12.91 µm against a zero prediction to 7.83 µm. The force-path labels and paired differences are supervision only. The component also output a response on 37 of 1,138 quiet cases. These numbers exclude other routes. The [full-bed pulse test](../../Documentation/Media/Solvers12/TransmissionDistribution.csv) matched 6,780 grain IDs across both baskets. After 100 ms, 213 grains with 12 slats and 687 with 21 slats moved more than 50 µm in both requested directions relative to the stationary control. The counts were 1 and 1 for version 11 and 6 and 47 for compact TRACE. This establishes greater sensitivity. The correct amplitude and timing for real litter are unknown.

## Losing support

![Vertical errors at different heights in the released columns](Air/Results/Columns.svg)

Vertical error at 100 ms was **0.078 mm** for the original 264 pre-impact IDs, down from 2.816 mm. All 352 original release IDs moved by 50 ms. The 22-deep extrapolation still exposed a delay. At 50 ms the upper two levels had yet to respond. All moved by 100 ms, but the top fell only about 14.77 mm of the expected 49.03 mm. No stationary detached grains were observed in the ordinary or shaken withdrawal checks. [Limits and raw tests](Air/README.md)

## Transfer to the paper benchmark

[Tensor Relay](Sand/README.md) evolves a separate contact model with material-point interpolation, tensor memory and a recurrent neuron. It carries substantial assumptions about continuum motion. Each observation uses 14 internal rounds in 2D or 10 in 3D. The authors’ original code uses different internal operations. No cross-model speed claim follows.

Mean position error fell **48.70%** against the authors’ checkpoint across all 30 public 2D cases and **74.36%** against the paper’s published 100-case 3D appendix. The full 3D comparison is based on published rows. Only the smallest 3D case was directly replayed with the authors’ weights. The historical analytical material-point hybrid was more accurate than this experiment. [Controls, independent rerun and limitations](Sand/README.md#what-learning-contributed)

![Mean position and velocity errors through 300 steps](Sand/Results/Rollout.svg)

## Next experiment

Hold out whole scoop motions, geometry families and contact histories. Compare one versus several persistent contacts, and increase the speed at which learned motion crosses long columns. Train on autonomous bed rollouts that include inspection delays. Measure pulse onset, missed responses, incorrect activation and settling against an independently refined DEM trajectory. Keep the full time series of overlaps, GPU tails and bandwidth in the selection criteria.
