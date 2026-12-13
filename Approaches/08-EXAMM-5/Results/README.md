# EXAMM - 5 on the RTX 5070 Ti

[Explore the strokes](GPU/Report.html) · [Trial records](GPU/summary.csv) · [Scorecard](GPU/scorecard.csv) · [Decision](GPU/decision.json) · [Build hashes](GPU/assets.csv)

EXAMM - 5 used **5.2% to 17.9% less GPU time** than Sift's compact TRACE solver. It missed the project goal of 30% on all three paths. Grains also overlapped farther during the dig and after the hold. This comparison is specific to the local scenes and their different integrators. It does not test the full model from the TRACE paper.

## Cost for the same simulated interval

Each number is the mean solver time in milliseconds per 1/60 s of simulation. Rendering and benchmark readback are excluded. The [protocol](../Check/README.md) uses GPU timestamps, 1,850,398 permanent grains, the same 8.357807 kg starting bed and [identical poses](GPU/strokes.csv). A trial lasts 220 frames, each with eight nominal steps. Five configurations ran twice on each of three strokes, reversing order on the second run. Nine instrumented replays measured the [kernel groups](GPU/profile.csv) separately.

| Stroke | TRACE Auto | EXAMM - 4 | 5 without substeps | 5 analytical | EXAMM - 5 | 30% goal | Time saved vs TRACE |
|---|---:|---:|---:|---:|---:|---:|---:|
| Straight, 12 slats | 25.41 | 27.52 | 19.98 | 20.28 | 20.85 | ≤17.78 | 17.9% |
| Tilted, 7 slats | 28.17 | 41.35 | 22.39 | 24.98 | 25.46 | ≤19.72 | 9.6% |
| Return arc, 17 slats | 29.38 | 35.46 | 23.24 | 27.15 | 27.85 | ≤20.57 | 5.2% |

The mean savings fall short even before the confidence checks. Two repeats yield one reversed pair on each path. The protocol needs at least six pairs for a positive decision. All results share a packing and the straight stroke was used during development. Fresh packings and blind strokes are required for generalization. Even the fastest EXAMM - 5 average exceeds the 16.67 ms available for real-time simulation at 60 Hz before rendering.

### Where the GPU time goes

| Stroke | Grid and prediction | Main contact solve | Extra local steps | Observation and copy |
|---|---:|---:|---:|---:|
| Straight | 3.30 ms | 13.49 ms | 4.52 ms | 0.10 ms |
| Tilted | 3.24 ms | 13.60 ms | 8.01 ms | 0.10 ms |
| Return arc | 3.29 ms | 16.12 ms | 8.01 ms | 0.10 ms |

All nine instrumented trials returned 220 valid frames. These are separate replays, so their sums can differ from the uninstrumented means. The main pass combines neighbour lookup, history access, recurrent inference, friction, spin and projection. The isolated network timings exclude most of that work. Mean cost during frames 42–74 rose to 38.35, 64.27 and 64.24 ms on the three respective paths. **EXAMM - 5 saves time during the hold but costs more while digging.** Average TRACE time during frames 42–74 was 32.99, 34.65 and 35.84 ms. Over the last 60 frames EXAMM - 5 used 16.54, 17.40 and 20.40 ms, compared with 27.57, 31.58 and 32.62 ms for TRACE. The difference matters during interactive simulation. On the tilted stroke, the 95th percentile frame took 71.78 ms with EXAMM - 5 and 40.39 ms with TRACE. Focus optimization on contacts in the moving region and monitor overlap throughout the dig.

## Compression and settling

The frame 74 scan measures depth in micrometres at the 99th percentile among overlapping pairs. Severe pairs overlap by more than half the sum of their radii. Fractional counts are averages across two trials. The pair scan uses CPU geometry independent of the producing shader.

| Stroke | Dig p99, TRACE / 5 | Severe pairs, TRACE / 5 | Severe pairs, 4 / 5 without substeps | End p99, TRACE / 5 |
|---|---:|---:|---:|---:|
| Straight | 214.8 / 327.8 | 0.5 / 153.5 | 59,262.5 / 5,932 | 157.7 / 197.1 |
| Tilted | 289.8 / 375.9 | 50 / 3,181.5 | 100,018.5 / 13,501.5 | 161.6 / 196.2 |
| Return arc | 304.4 / 350.0 | 50.5 / 2,191 | 65,345.5 / 12,548.5 | 167.7 / 203.1 |

Compared with EXAMM - 4, version 5 cut GPU time by 21.5–38.4% and severe dig overlaps by 96.6–99.7%. All six EXAMM - 5 trials ended with zero severe pairs, as did TRACE. Their lift behavior differs. On the straight stroke TRACE averaged 9,138 grains above 75 mm at lift and EXAMM - 5 averaged 5,718. A larger count by itself cannot establish accuracy.

The clearest improvement within version 5 came from local substeps. Turning them off increased severe overlap on every stroke. The learned configuration used 1.9–2.9% more time than the analytical control with substeps. Its dig p99 was slightly smaller on every stroke. This comparison includes different trajectories, so the time difference also includes contact counts. [Isolated network timings](../Evolution/Hardware/README.md) address inference cost separately.

## Why the first build failed

The first Unity scene cycle preserved the count and mass while the unweighted mean grain height fell from 25.32 mm to 8.69 mm at lift and 6.06 mm after tipping the scoop. The contact cache then lost history. The first single-frame test could not expose this failure. Follow-up tests saw settling and rising contact counts before the first overflow. Increasing the cache size alone would not address the collapse.

- A newly activated sleeper used to lose its support flag immediately. It now preserves that flag for the first prediction. A contact inside the friction cone can support a vertical load. Multiple inclined contacts can resist compression together if at least one is supported or closing. The positional adjustment pays for the remaining gravity drift only.
- In the [contact shader](../Contacts.hlsl), velocity cancellation is analytical. The model modulates a smaller rebound and tangential response. A separate capped response handles existing compression above 9% of the combined radii. Near a moving scoop, three or more simultaneous contacts can receive a bounded extra separating velocity in the projection direction, with credit for the outward response already applied. This approximation can add energy. The same moving-region response applies to the substeps-off control.
- Prediction puts all grains into the neighbour grid. Once the last local pass finishes, its index storage is reused for a list of awake grains. The DLL dispatches contact work indirectly. An empty list, sparse nonconsecutive owners, wake-up, fully active patches and history reuse are covered by the [software checks](software.txt).

The Unity test tips the scoop after lift. The timed benchmark holds it still. At frame 101 of the Unity test the revised bed averaged **24.74 mm** with 5,456 grains above 75 mm. After tipping, it averaged **24.45 mm**. Both reset and a fresh reload returned to 25.32 mm. The log reader correctly rejects the original cycle.

| First build at lift | Repaired build at lift |
|---|---|
| ![Original bed after collapse](before-lift.png) | ![Repaired bed carrying the scoop load](after-lift.png) |

The [frame records](GPU/frames.csv) contain 6,600 timed frames. No configuration lost contact history. EXAMM - 5 stayed above 24.39 mm across all recorded frames and finished at mean heights of 24.59, 24.60 and 24.54 mm across the three paths. A 20 mm regression floor now catches global collapse in both the native driver and independent score reader. The [application check](../Check/Player.cjs) checks the actual Unity cycle, including lift, reset and reload. [Application readings](player.csv) and [standalone gravity and rail checks](GPU/probes.txt) are separate from timing.

## What the network contributes

We reran the same 33 small DEM fixtures with the revised normal response, using the existing genome and an analytical control for each rule. We give each case equal weight. The [original rollout](../Evolution/Results/rollouts.csv) was reproduced byte for byte before running [the revised decoder](../Evolution/Results/stabilized.csv). This CPU diagnostic keeps the same integrator across both rules. It omits the solver’s local projection, sleep and scoop stepping.

| Rule | Analytical position RMSE | Learned position RMSE | Cases improved | Learned runs with negative inferred dissipation |
|---|---:|---:|---:|---:|
| Original | 0.909 mm | 0.766 mm | 32 of 33 | 20 |
| Stabilized | 0.935 mm | 0.924 mm | 29 of 33 | 22 |

The revised model improved mean position error by 1.27% and mean absolute dissipation error by 8.97% relative to its matched analytical control. Its absolute trajectory error worsened relative to the original learned rule. Negative inferred dissipation still indicates possible energy creation. The 144 passing isolated impact tests cannot establish energy conservation in dense contact networks.

## Next experiment

Train against the stabilized response and include the moving-tool projection in the rollout. Record wall work, projection work and per-contact energy before and after clipping. Use the analytical control as the minimum hurdle for a learned model. Test a smaller candidate using measured inference cost, then time the full solver with the same contact law and fresh beds. Keep TRACE unchanged for the full-bed comparison and audit paper fidelity separately.
