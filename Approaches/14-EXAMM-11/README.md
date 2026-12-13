# EXAMM - 11 · When a grain loses support

**Press F4 in the scene menu.** This scene has its own [EXAMM11.dll](../../Assets/StreamingAssets/Approaches/14-EXAMM-11) and GPU kernels. Version 10 and all earlier solvers remain selectable. Every reset starts with the same 1,850,398-grain bed and clears the history.

**The suspension regression reproduced in versions 9 and 10.** Both held every one of 352 unsupported grains at its starting coordinates for a full second. Version 11 moved all 352 within 50 ms. After withdrawal, the two full-bed scoop tests found no frozen, detached grains under the test's 0.20 mm contact tolerance. These checks cover a finite set of initial conditions and observation windows.

![EXAMM - 11 in the Windows player during lift](Results/Lift.png)

[Release and withdrawal results](Air/README.md) · [Training](Train/README.md) · [GPU comparison](../../Documentation/Media/Solvers11/README.md) · [Sand experiment](Sand/README.md) · [Original TRACE checkpoints](Authors/README.md) · [Build guide](../../Documentation/Development.md)

## How the regression happened

In the [version 10 shader](../13-EXAMM-10/BedContacts.hlsl), the first decision considers only the grain's movement, nearby movement and the tool's travel. If none of them exceeds its threshold, the shader clears displacement and memory and returns. A grain released from rest can therefore miss every opportunity to predict a fall. The network never sees the missing support. The [same failure with version 9](Air/Results/Comparison.md) shows that this possibility predates version 10.

A height threshold alone cannot establish suspension. During the loaded hold in version 11, 93 elevated grains barely moved, yet all had a path through contacts to the tool or bed when inspected. After ordinary withdrawal in version 10, two grains that had travelled more than 1 mm became completely stationary without support for two seconds. The [air audit](Air/README.md) separates these events from gaps already present in the starting bed.

![Release from rest and pre-impact travel errors](Air/Results/Suspension.svg)

After regenerating the air audit, run `python -B Approaches/14-EXAMM-11/Test/Suspension.py` at the project root. The [regression check](Test/Suspension.py) verifies the two historical failures, every release time and six full-bed observation windows. Without fresh captures it checks the archived counters only.

### Where errors remain

At 100 ms the expected drop in a drag-free reference is 49.03 mm. The uppermost grains of vertical stacks dropped only about 39.73 mm. The pre-impact vertical RMSE across the 264 eligible grains was **2.82 mm**. Horizontal rafts spread sideways. Releasing a cluster reliably and predicting its correct trajectory are different tests.

## What the model learns and what the code decides

This is a hybrid of learned motion, learned contact responses and explicit scheduling. The [C++ runtime](EXAMM11.cpp) advances a 400 Hz clock, samples the rigid tool pose and dispatches the [compute shader](Contacts.hlsl). Unity supplies controls and rendering. No Unity collision or rigid-body solver moves the litter.

```mermaid
flowchart TD
    A["Every grain in the spatial index"] --> B["Activity and periodic support checks"]
    B --> C["Geometry, neighbours and prior motion"]
    C --> D["Support evidence and group classification"]
    D --> E["Learned flight and incoming motion"]
    D --> F["EXAMM recurrent core and contact decoder"]
    F --> G["Learned lateral transfer for active contacts"]
    E --> H["Two neural contact exchanges"]
    G --> H
    H --> I["Publish positions and update history"]
    B --> J["Keep quiet positions until inspected again"]
    I --> A
    J --> A
```

- **Learned.** The DEM recurrent core and radial contact functions come from version 10. New fitting estimates the flight response, the contribution of a falling neighbour, lateral transfer and evidence for local support. The training objective for flight includes accumulated position and velocity error. [Training inputs and fits](Train/README.md) describe the 120 new cases, older DEM windows and thresholds estimated from data. No new topology search was performed.
- **Specified in code.** The graph radius, tool and tray geometry, vector directions, pooling, decision structure, limits on the dense motion output and the choice of which predictor runs are engineered. All grains are inspected initially. A quiet grain without recent input is revisited at least once every 16 updates, or 40 ms. This can delay a response. The two contact passes can run on a stationary proposal if learned pair activation exceeds its training threshold.
- **Scope.** No fixed gravity acceleration, separate collision impulse or hard overlap projection is added after the learned update. The learned flight layer is a low-dimensional recurrence. Its form assumes a preferred vertical direction. The model has no separate spin state and does not retain a friction history for each pair.

The [component check](Results/components.json) holds out 18 scenes. With one to four observations hidden from the upper grain of a column, fitting the incoming-motion weight reduced 12-step position RMSE from 1.491 to 0.159 mm. This diagnostic supplies the lower grain's recorded motion at the delayed start. It excludes the GPU's scheduling, neighbourhood changes and subsequent contact exchanges. Run `python -B Approaches/14-EXAMM-11/Test/Holdout.py Checks/Examm11` after generating the reference data.

## Why this build was selected

We used the same scoop path and release fixture during development. Neither is a blind validation of this build. The [six pilot records](Results/pilots.csv) include failed configurations. GPU times below are single runs.

| Pilot | Change | Mean GPU ms | Outcome |
| --- | --- | ---: | --- |
| 1 | Apply the first release classifier throughout the bed | 220.60 | Mean height fell from 25.24 to 19.48 mm before the scoop arrived. |
| 2 | Widen possible grain support | 186.06 | Premature compaction persisted. |
| 3 | Distinguish free movement from active contact in the next observation | 111.63 | The starting bed held, then the disturbance spread after contact. |
| 4 | Restrict lateral transfer to accepted contact predictions | 14.28 | The bed held. Some stacked grains stayed behind, and flat clusters fell slowly. |
| 5 | Fit packing and high-contact activation thresholds, propagate group motion | 14.48 | No stationary releases. Top-of-stack travel remained short. |
| 6 | Replace direct sender substitution with the fitted arrival response | 14.49 | No stationary releases. The early error in stacked grains remained. |

These changes were sequential. Some pilots alter several decisions together. Pilot 6's 100 ms release RMSE was 2.816 mm versus 2.806 mm for pilot 5. We kept the learned arrival model to test the effect of fitting the transfer response directly. It did not improve that full-system metric.

## Full-bed and Sand results

The [39-stroke timing comparison](../../Documentation/Media/Solvers11/README.md) measured 14.82 ms of GPU time per simulated frame for version 11, 13.56 for version 10, 12.07 for Grain GPU and 25.06 for compact TRACE. Severe overlap peaked at 1,048 pairs at the [122 common sample times](../../Documentation/Media/Solvers11/peaks.csv), versus 1,173 for version 10 and 265 for compact TRACE. Version 11 ended each timed run with zero severe pairs. Different lifted quantities and the limited [lateral response](../../Documentation/Media/Solvers11/TransmissionTables.md) prevent an accuracy claim. The [player check](Results/player.csv) covers the delivered build.

The [offline Sand model](Sand/README.md) shares this research iteration but has a different decoder and recurrent path. Its 300-step mean position error improved against version 10 Hybrid by 38.9% in 2D and 50.3% in 3D. It still trails the published TRACE means. See the [authors' released checkpoints](Authors/README.md) for direct replays and the distinction between those results and the compact SIFT scene.
