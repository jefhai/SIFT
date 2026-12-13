# EXAMM - 10 · Learning motion at 400 Hz

**Which training data help a recurrent model carry motion through a bed of grains?** We trained one model on discrete element simulations (DEM), one on material point simulations (MPM) and one on an even mix of both. All predict 2.5 ms of motion per update. Hybrid performed best on long Sand trajectories. DEM gave the most useful balance of speed, contact quality and early motion transfer in the litter experiments. None met the combined accuracy and performance goal.

**Try it in SIFT.** Press **F3** in the scene menu. Press **Tab** and use **Motion model** to switch from DEM to Hybrid or MPM. This refills the bed and clears the network memory. All three models run in [EXAMM10.dll](../../Assets/StreamingAssets/Approaches/13-EXAMM-10). DEM and MPM name the sources of the training trajectories. Neither numerical teacher runs in the scene.

[Build and run](../../Documentation/Development.md) · [Training](Train/README.md) · [Sand](Paper/README.md) · [Shake](Shake/Transmission.md) · [Full-bed test procedure](Check/Methods.md) · [All GPU solvers](../../Documentation/Media/Solvers10/README.md)

![EXAMM - 10 DEM at the lift checkpoint in the Windows player](Results/Lift.png)

In the Windows player check, 19,092 grain centres rose above 75 mm at this checkpoint. That count includes grains in flight. Reset and reload both restored the original 8.358 kg bed.

## What the network predicts

```mermaid
flowchart TD
    A["Position, prior displacement, nearby grains and surfaces"] --> B["20 scalar observations and 8 direction vectors"]
    B --> C["Shared EXAMM recurrent graph"]
    C --> D["Learned activity and motion decoder"]
    C --> E["Memory for this grain at the next update"]
    E --> C
    B --> D
    B --> F["Linear motion estimate fitted from data"]
    F --> D
    D --> G["Proposed positions"]
    G --> H["Two learned contact exchanges with rebuilt neighbourhoods"]
    H --> I["New position and displacement"]
    I --> A
```

The [native scheduler](EXAMM10.cpp) passes the scoop pose at each update. A 60 Hz frame requests eight ticks of the host's 480 Hz clock. Carrying the fractional interval forward gives 6, 7 and 7 predictions per three frames. All 1,850,398 grains stay in the spatial index. The model shares weights across grains and stores recurrent values per grain. It can skip an inactive grain's decoder. No independent spin state or persistent memory for a particular pair is stored.

The [observations](Features.h) encode geometry and motion. The network learns the motion coefficients, including the contribution along the vertical direction, and [contact messages](Results/edge.md). No separate gravity, impulse, friction or overlap correction follows inference. The model design still makes assumptions about directions, local interactions and when a grain can remain stationary.

## How the three models were trained

- [DEM](Data/README.md) uses 1,000 independently seeded 144-grain scenes with named [input folders](Data/Inputs). Of these, 800 supply 11,059,200 training transitions, 100 are reserved for validation and 100 for testing. The corpus includes 300 paired pulse cases.
- [MPM](MPM/README.md) uses a subset of the public Sand and Sand-3D training files. We separated 57 training and 13 validation trajectories before sampling windows. The public test files were excluded from fitting.
- [EXAMM search](Evolution/README.md) evaluated 2,000 proposals per model across five seeds. The fitness includes a proxy for grains receiving motion indirectly. [Decoder training](Train/README.md) used equal batch budgets. Hybrid received half of every batch from each source. All models used synthetic support examples for contact learning. Hybrid stores separate edge coefficients by coordinate convention. The differences cannot isolate training data alone.

## What improved and what failed

**Full litter bed.** The first [pilot strokes](Results/pilot.csv) became unstable. We stopped those trials and calibrated the [activity decisions and output scale](BedContacts.hlsl) on training windows. We chose DEM as the default after observing the full-bed behaviour. The stroke was used during development. These are measurements on a known task.

![Three trained models on the full 1,850,398-grain stroke](../../Documentation/Media/Solvers10/Variants/Comparison.svg)

In the [three-model run](../../Documentation/Media/Solvers10/Variants/means.csv), DEM took 13.78 ms per simulated frame. Hybrid took 122.29 ms and lifted relatively few grains. MPM took 38.78 ms and left about 810,146 severely overlapping pairs after tipping. The three models remain selectable for comparison.

In the separate [twelve-solver run](../../Documentation/Media/Solvers10/means.csv), DEM averaged **13.44 ms**, versus 14.84 for version 9, 24.77 for compact TRACE and 11.94 for Grain GPU. This measures GPU work inside the solver callback, excluding rendering. The [timing by phase](../../Documentation/Media/Solvers10/StrokeTime.svg) shows the cost of the sweep and lift. A low mean can hide slow frames and underactive grains.

![Severe overlaps and lift at aligned times throughout the stroke](Results/Stroke.svg)

The [aligned audit](Results/peaks.csv) samples 122 common instants at 40 Hz. Peak severe pair counts were 1,230 for DEM, 7,729 for version 9, 237 for compact TRACE and 310,296 for Grain GPU. At [all 1,226 native updates](Results/native.csv) of another DEM run, the peak reached 1,272 and the final count was 53. No tray intrusions over 1 µm were detected. Particle contacts remain the larger geometric error.

**Propagation.** In [independent DEM tests](Train/DEM-test.md), DEM had 0.393 mm indirect response error after 10 ms versus 0.607 mm for predicting no response. Its advantage shrank to 6.5% by 240 ms. Hybrid had the smallest mean position error at step 95, but a single large miss by DEM changed the ranking. In the [matched full-bed shake](Shake/Transmission.md), the larger mean response of version 10 came mainly from the sides of the scoop. The median was zero. No physical litter measurement is available to establish the correct response.

**Sand.** The [offline evaluation](Paper/README.md) retains the original motion head. It does not use the later bed calibration. Hybrid improved 3D mean error by 5.81% relative to MPM alone. It still had 2.32 times the [published TRACE](https://arxiv.org/html/2609.02991v2) error. Turning off both activity decisions on the 13 validation cases eliminated almost all exact stops but barely changed position error. A priority for the next experiment is to measure travel and velocity loss over many predicted steps, including the grains that remain active.

## Verification

[Shader parity](Check/Parity.md) compares 77,824 predictions per model against the training implementation. [Native tests](Check/Methods.md) verify identical initial beds, update counts and selected CPU versus GPU geometry counts. The [player check](Results/player.csv) records the final Windows build's scene and reset measurements. Earlier DLLs remain separate. The local compact TRACE scene and the published TRACE results are distinct comparisons.
