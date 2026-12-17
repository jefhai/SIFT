# SIFT

> [!IMPORTANT]
> **SIFT is a research project exploring how neural networks can simulate granular physics.** The results are preliminary. We use a scoop moving through dry litter to study what a model learns about contact, motion and settling.
>
> - **Grain GPU** approximates particle contacts and friction. We use it to generate training examples. Its behaviour has yet to be calibrated against physical measurements of litter.
> - **SIFT’s TRACE scene** uses a compact, locally trained adaptation of the published architecture. Its timing and accuracy cannot be attributed to the [published model](https://arxiv.org/html/2609.02991v2). We label the paper’s results separately.
> - **EXAMM** scenes are experiments. A fast model can still let grains overlap, enter the tray floor or stop in midair. The networks have no established real-world accuracy.
> - **Testing is under development.** The chart uses one GPU, one bed and one scripted scoop path that we also used during development. Six runs per solver measure variation for the four latest comparisons. The eleven older rows use three archived runs each. They cannot establish general performance or physical accuracy.

**EXAMM‑20 · Auger** · [Open SIFT in your browser](https://jefhai.github.io/SIFT/) · [Download Windows x64](https://github.com/jefhai/SIFT/releases/download/examm-20/SIFT-EXAMM-20-Windows-x64.zip) · [Release and checksum](https://github.com/jefhai/SIFT/releases/tag/examm-20)

Open **Auger** (F12 on Windows), choose **EXAMM‑20** under **AI Model**, and select **300,000 grains**. The network was trained on CPU with native EXAMM. The solver automatically splits each physical interval into two steps for 250 ms after grains enter. EXAMM‑19 remains available as a baseline. [Method](Approaches/23-EXAMM-20/README.md) · [Results](Approaches/23-EXAMM-20/Results/Report.md) · [EXAMM‑19](Approaches/22-EXAMM-19/README.md) · [Material controls](Documentation/Auger.md)

| Auger at 300,000 grains | FPS over 600 frames | Slowest 60-frame block |
|---|---:|---:|
| Windows D3D11 | 71.18 | 62.79 |
| Edge WebGPU | 70.53 | 65.65 |

A separate [test of the extracted Windows release](Approaches/23-EXAMM-20/Results/windows-release.csv) averaged **69.50 FPS** over the same 600 frames. The development benchmark used a single RTX 5070 Ti, 1366 × 768 rendering and a 150 rpm auger. Both runs include the initial release and advance 10 simulated seconds. The separate 600-frame contact audit found no losses at frame boundaries. It can miss losses between observations.

EXAMM‑20 passed **21 of 22** initial physics checks. Bare-floor pour height error reached 21.67% against a 20% limit. All 40 geometry comparisons passed across four further runs. The dense idle bed retained about 11.7 times as much kinetic energy per kilogram as EXAMM‑19 after two seconds. The chart below covers smaller reference piles. The historical scoop comparisons use a different workload.

![Error relative to each acceptance limit for the first and corrected EXAMM-20 solver](Approaches/23-EXAMM-20/Results/Correction.svg)

[EXAMM‑18 benchmark archive](Approaches/21-EXAMM-18/Results/Report.md) · [EXAMM‑18 release](https://github.com/jefhai/SIFT/releases/tag/examm-18)

**EXAMM - 15** · [Replacing TRACE’s edge GRU](Approaches/18-EXAMM-15/README.md) · [Results](Approaches/18-EXAMM-15/Results/comparison.csv) · [Reproduction](Approaches/18-EXAMM-15/Reproduce.md)

This offline Sand experiment keeps the authors’ graph, spatial attention and decoder fixed. We extracted 2,048 pair histories from recorded particle positions and held out 512 for evaluation. The compact cell used 9–10 stored values per edge versus 16 for the GRU. TRACE had lower position error on both short validation forecasts. The interactive scene comparison below is a separate experiment.

**EXAMM - 14** · [Results](Approaches/17-EXAMM-14/README.md) · [Sand experiments](Approaches/17-EXAMM-14/Sand/README.md) · [Training dashboard and motion replays](Approaches/17-EXAMM-14/Sand/Training.html)

The Sand model averaged 0.09559 position RMSE in 3D versus 0.09891 for published TRACE. The paired interval includes a tie. In 2D it averaged 0.13669 versus 0.09326. The separate **F7** litter model improved controlled lift error by 5.15% over version 13 and increased GPU time by 9.56%. The historical scoop chart below runs through version 13. Open the dashboard from a local checkout to load its replay files.

![GPU time and contact measurements across Grain, compact TRACE and thirteen EXAMM versions](Documentation/Media/Solvers13/Comparison.svg)

**EXAMM - 13 reduced severe overlaps during scooping, but lost support on a controlled lift.** Its mean GPU time was **18.53 ms** per frame for 1,850,398 grains, versus 25.50 ms for compact TRACE, 15.96 ms for EXAMM - 12 and 12.45 ms for Grain. The reduction versus TRACE was 27.31% on average and 12.29% at P95. Both missed the 30% goal. These timings exclude rendering.

At [122 matched instants](Approaches/16-EXAMM-13/Results/Peaks.csv), severe overlaps averaged **3.97 pairs** for version 13, 23.62 for version 12 and 3.95 for compact TRACE. A severe pair has a centre distance under half the sum of the two radii. The peak for version 13 was 343 pairs. Counting only the end of the sweep would miss it.

In an [equal-load lift](Approaches/16-EXAMM-13/Reference/README.md), moving grains diverged from the independent discrete element simulation by **20.96 mm** root mean square for version 13, 18.93 mm for version 12 and 4.46 mm for compact TRACE. Grains spread off the rear support before the stop. On the full bed, the pile still appeared to grow after braking even as mass above the deck decreased.

**Sand benchmark** · The [Table 5 comparison](Approaches/16-EXAMM-13/Table5/README.md) measures EXAMM - 13 and a local MPM reconstruction on 130 public Sand test scenes. The frozen model runs faster than local MPM but has higher trajectory error than the published TRACE results in both dimensions. The Sand runs use a different workload from the scoop chart and a different GPU from the paper.

[GPU measurements](Documentation/Media/Solvers13/README.md) · [EXAMM - 13 research](Approaches/16-EXAMM-13/README.md) · [Lift measurements](Approaches/16-EXAMM-13/Results/Lift.svg) · [Authors’ TRACE comparison](Approaches/14-EXAMM-11/Authors/README.md) · [Previous comparison](Documentation/Media/Solvers12/README.md)

**Offline Sand accuracy** was measured with a separate recurrent tensor model. Mean position error was 48.70% lower than the authors’ TRACE checkpoint across 30 2D cases and 74.36% lower than the published results across 100 3D cases. The direct 3D checkpoint replay covered one case. The offline model uses material-point priors and multiple internal rounds. The [controls and limitations](Approaches/15-EXAMM-12/Sand/README.md) explain why the accuracy and GPU figures cannot be combined into one result.

The Windows player includes the research scenes and Auger. The scoop scenes use C++ solver DLLs. Unity renders the tray and grains, handles the camera and passes scoop poses to the active DLL.

[Run SIFT](#run-sift) · [Earlier GPU timing](#gpu-timing) · [Inside EXAMM - 7](#inside-examm---7) · [Sand tests](#sand-tests) · [Scene archive](#scene-archive)

## Why grains stayed in the air

Versions 9 and 10 could skip an unsupported grain before the network had a chance to predict its fall. We released 352 grains from rest, including isolated grains, horizontal groups and vertical stacks. In both earlier versions all 352 stayed fixed for a second. **Version 11 started all 352 moving within 50 ms.** The top grains of stacks still fell about 9 mm too little in the first 100 ms.

![Drop distance through columns of different heights](Approaches/15-EXAMM-12/Air/Results/Columns.svg)

EXAMM - 12 reduced 100 ms vertical error on 264 pre-impact grains from **2.82 to 0.078 mm**. All 352 original release IDs moved within 50 ms and neither withdrawal test found stationary detached grains. In a new 22-grain column test, travel was still delayed above level 18. See [the release study](Approaches/15-EXAMM-12/Air/Results/Report.md) and [the original regression](Approaches/14-EXAMM-11/Air/README.md).

## How shaking reaches the upper grains

We compared a 9 mm left or right pulse with a stationary hold. The same 6,780 grain IDs stayed clear of the scoop across all five solvers and both baskets through 100 ms. For each ID we asked whether it moved more than 50 µm in the correct direction in **both** trials relative to the hold.

| Slats | EXAMM - 11 | EXAMM - 12 | Compact TRACE | Grain GPU |
|---|---:|---:|---:|---:|
| 12 | 1 | **213** | 6 | 841 |
| 21 | 1 | **687** | 47 | 158 |

![Lateral response to reversing the scoop](Documentation/Media/Solvers12/TransmissionBands.svg)

More grains responded in version 12. Their median signed response was still zero with 12 slats and only 2.83 µm with 21. Without an independent reference for this bed, stronger movement may also mean that the model transmits too much motion. The [paired sample](Documentation/Media/Solvers12/TransmissionDistribution.csv) uses the intersection across baskets. The [single-basket tables](Documentation/Media/Solvers12/TransmissionTables.md) use larger groups. The [earlier comparison](Documentation/Media/Solvers11/README.md) used a different set of solvers and IDs.

## The same scoop in three solvers

These earlier captures compare the three scenes shown. Each column starts with the same bed and follows the same 12-slat scoop motion. The GIFs advance together in **simulation time**. The labels show mean GPU time per simulated frame, measured separately from rendering. Lower is faster.

**Basket view** · Watch how much litter stays against the back and how quickly the slots clear.

![Synchronized overhead renders of Grain GPU, compact TRACE and EXAMM - 7 digging, lifting, draining and tipping](Documentation/Media/Scoop.gif)

**Side view** · Look under the basket as the grains fall through and the bed settles.

![Synchronized side renders of the three solvers showing the flow through the scoop](Documentation/Media/Sift.gif)

In the rendered lift at frame 101, **26,664** grains were above 75 mm in Grain, **8,692** in compact TRACE and **4,858** in EXAMM - 7. The count includes airborne grains. It measures a visible difference between solvers, without establishing which matches a physical scoop.

## GPU timing

![GPU timing by scoop phase, with three-run averages, ranges and 95th percentiles](Documentation/Media/Stroke.svg)

In the earlier three-scene benchmark, Grain averaged **11.87 ms**, compact TRACE **28.27 ms** and EXAMM - 7 **32.02 ms** per simulated frame. EXAMM - 7 was most expensive as the scoop moved from sweeping to lifting. An [earlier run during other work](Documentation/Media/Timing/Concurrent/summary.csv) gave substantially different timings, including a different ordering. The chart uses a repeat after that work finished.

Each run advances 184 frames on an RTX 5070 Ti. Each frame contains eight nominal steps at 480 Hz. Solver order rotates over three runs. The local TRACE scene uses a compact network trained for this project. The paper's full TRACE network was not timed here.

[Frame measurements](Documentation/Media/Timing/frames.csv) · [Run summaries](Documentation/Media/Timing/summary.csv) · [Recording and benchmark procedure](Documentation/Media/Timing.md)

<details>
<summary>Three additional scoop paths with EXAMM - 6, EXAMM - 7 and compact TRACE</summary>

![Mean frame time and severe overlaps during straight, tilted and curved strokes](Documentation/Media/GPU.svg)

This earlier study uses a longer hold, one trial per path and EXAMM - 6 in place of Grain. EXAMM - 7 allowed substantially more compression. [Protocol and measurements](Approaches/10-EXAMM-7/Results/README.md)

</details>

## Inside EXAMM - 7

One **52-parameter network** predicts normal and tangential impulses for every active pair. Contacts share weights. Each contact keeps its own recurrent state while its two grain IDs stay paired. A second model uses neighbouring contacts to weight the predicted impulses.

![EXAMM - 7 physics step showing the evolved pair network, fitted models and coded constraints](Documentation/Media/Network.svg)

EXAMM evolved the pair network. The wall response, gravity, free-flight motion, mass, spin and friction use separate fits to simulated observations. Geometry, collision detection, static support, overlap correction and limits on energy and velocity remain in code. Resetting the recurrent state slightly improved held-out pair error, so the current experiment shows no clear benefit from memory.

<details>
<summary>Contact graph, recurrent cell and training diagrams · TRACE figure topics 2–7</summary>

![How a neighbourhood is built and how contact history is kept or cleared](Documentation/Media/Method/Graph.svg)

![Delta recurrent unit and bounded normal and tangential impulse decoder](Documentation/Media/Method/Recurrent.svg)

![EXAMM evolution, validation and final selection from three search seeds](Documentation/Media/Method/Training.svg)

[Equations and implementation](Documentation/Media/Method/README.md) · [Training simulations](Approaches/10-EXAMM-7/Data/README.md) · [Evolution results](Approaches/10-EXAMM-7/Evolution/README.md)

</details>

## Sand tests

**The authors’ TRACE model and the compact SIFT scene are different baselines.** We used the [released checkpoints and Python model](Approaches/14-EXAMM-11/Authors/README.md) for direct CPU comparisons on public Sand inputs. SIFT’s full-bed timing chart uses a smaller, separately trained model. It has 4 latent channels, 4 memory values and 2 message-passing rounds. The authors’ checkpoints use 128, 16 and 8 respectively.

### EXAMM - 12

![Sand prediction errors over 300 steps](Approaches/15-EXAMM-12/Sand/Results/Rollout.svg)

| Mean position error | EXAMM - 11 | EXAMM - 12 | Authors’ TRACE | Source for TRACE |
|---|---:|---:|---:|---|
| 2D Sand | 147.70 mm | **47.72 mm** | 93.03 mm | 30 direct replays |
| 3D Sand | 113.73 mm | **25.36 mm** | 98.91 mm | 100 published appendix rows |

An independent scoring driver repeated all 130 simulations. The [tensor model](Approaches/15-EXAMM-12/Sand/Method.md) evolves 27 parameters and two optional connections per dimension. It trained on 41 distinct 2D and 16 distinct 3D scenes, using the available training-file slices. It sometimes crossed the nominal box. The earlier analytical EXAMM - 6 hybrid achieved lower position error. Comparisons against these familiar public tests are exploratory.

### EXAMM - 11

![Direct replays with the authors' weights and the offline EXAMM - 11 model](Approaches/14-EXAMM-11/Authors/Results/Checkpoint.png)

Across all 30 direct 2D replays the authors' checkpoint achieved 0.09303 m mean position error, versus 0.14770 m for Relay. The 3D checkpoint replay covered **one scene**, selected for its small particle count. Relay had lower mean position error there, but higher final position and velocity errors.

The separate [EXAMM - 11 Relay experiment](Approaches/14-EXAMM-11/Sand/README.md) reduced mean rollout position error relative to version 10 Hybrid by **38.9% in 2D and 50.3% in 3D**. Short 2D errors and final-step velocity errors worsened. The offline model uses a different decoder from the interactive bed. The results cannot be combined into a single speed and accuracy score.

![Every 2D and 3D test scene against the published TRACE tables](Approaches/14-EXAMM-11/Authors/Results/Appendix.png)

On all 30 two-dimensional and 100 three-dimensional cases, Relay averaged 0.1477 and 0.1137 m. [TRACE v2, Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2) reports 0.0933 and 0.0989 m. Relay had lower error in 2 of 30 and 26 of 100 cases respectively. The goal of 30% lower mean position error remains open. See [all matched rows](Approaches/14-EXAMM-11/Authors/Results/appendix.csv) and [version 10’s training comparison](Approaches/13-EXAMM-10/Paper/README.md).

### Earlier EXAMM - 7 study

How accurately does the same contact model predict sand collapsing in a box? These charts use the [TRACE paper's public Sand tasks](https://arxiv.org/html/2609.02991v2#A1), with 30 two-dimensional scenes and 100 three-dimensional scenes. A separate [CPU version of EXAMM - 7](Approaches/10-EXAMM-7/Paper/README.md) predicts 300 steps from two initial states. The reference comes from a material point method (MPM) simulation. This transfer omits grain spin and uses different position updates from the interactive simulation.

**The target is 30% lower mean position error than published TRACE.** The learned graph reduced root mean square error (RMSE) relative to uniform contact weights by 11.90% in 2D and 4.10% in 3D. It missed the TRACE target in both dimensions.

![Mean rollout position error compared with uniform contact weights, published TRACE and the 30 percent goal](Documentation/Media/Sand.svg)

### Recreating the TRACE figures with EXAMM - 7

The figures below apply the paper's analyses to our own predictions. Published TRACE points come from its appendix. Curves and particle snapshots were computed from local replays. Where the paper compares multiple networks, we compare learned and uniform weights with the rest of EXAMM - 7 held fixed.

![Figure 16. Time-resolved position errors, overlap depths and distributions with published TRACE quartiles](Documentation/Media/Scaling/Figure16.svg)

Learned weights reduced average overlap from 25.99% to 20.76% of a diameter in 2D and from 18.21% to 17.31% in 3D. The remaining overlap and excess energy help explain why a good single-contact score can coexist with poor whole-scene results.

<details>
<summary>2D errors, energy and particle motion · Figures 8–11</summary>

![Figure 8. Position error for long and short rollouts and final deposit errors](Documentation/Media/Accuracy/Figure8.svg)

![Figure 9. Normalized kinetic energy and per-step parity with the reference](Documentation/Media/Accuracy/Figure9.svg)

At the final step the median predicted energy was still 26.8% of peak reference energy. The reference retained only 0.03%. In the snapshots, colour tracks each particle's original height. The short test restarts from recorded states every 20 predictions.

![Figure 10. Two lowest-error 2D test cases, with reference, short and long predictions](Documentation/Media/Trajectories/Figure10.png)

![Figure 11. Two highest-error 2D test cases](Documentation/Media/Trajectories/Figure11.png)

</details>

<details>
<summary>3D errors, energy, scaling and particle motion · Figures 12–15</summary>

![Figure 12. Error and kinetic energy over 100 three-dimensional scenes](Documentation/Media/Accuracy/Figure12.svg)

![Figure 13. Scaling of error, contact counts and CPU time with scene size](Documentation/Media/Scaling/Figure13.svg)

Median peak kinetic energy was 2.014 times the reference. The median ratio of final close-pair counts was 3.471 using TRACE's distance cutoff. These counts describe nearby particles in the output, including pairs outside the solver's own contact graph.

![Figure 14. Two lowest-error 3D test cases](Documentation/Media/Trajectories/Figure14.png)

![Figure 15. Two highest-error 3D test cases](Documentation/Media/Trajectories/Figure15.png)

</details>

<details>
<summary>Research context · Figure 1</summary>

![Publication counts grouped by research topic and year for the 34 studies selected in TRACE](Documentation/Media/Context.svg)

[Recount the selected references](Documentation/Media/Context.cjs) from the HTML of [TRACE v2](https://arxiv.org/html/2609.02991v2#S1.F1). SIFT is shown separately from published research.

</details>

[Accuracy and energy](Documentation/Media/Accuracy/README.md) · [Scaling and overlap](Documentation/Media/Scaling/README.md) · [Particle replays](Documentation/Media/Trajectories/README.md) · [All results and limits](Approaches/10-EXAMM-7/Results/README.md)

## Run SIFT

On a machine with the packaged Windows build, open **Play/Sift.exe**. For a fresh clone, open the repository in Unity 6000.5.6f1 and choose **Sift → Build Windows**. The repository includes the scene DLLs, compute shaders and initial bed. See the [build guide](Documentation/Development.md) for native compilation.

The menu runs oldest first, with TRACE beside Grain. **2** loads Grain · GPU, **5** loads TRACE and **0** loads EXAMM - 7. Press **F1** for EXAMM - 8, **F2** for EXAMM - 9, **F3** for EXAMM - 10, **F4** for EXAMM - 11, **F5** for EXAMM - 12, **F6** for EXAMM - 13 or **F7** for EXAMM - 14. **Enter** still opens EXAMM - 2. Press **Esc** to switch scenes. Every scene starts with a fresh bed and cleared contact histories. The slat setting carries over.

Use **Tab** to change slats and local scoop substeps. In EXAMM - 10, **Motion model** selects DEM (default), Hybrid or MPM. Changing models resets the bed. In EXAMM - 7, **Neighbour attention** switches between learned and uniform contact weights while keeping the other learned models active. Press **R** to compare from a fresh bed. EXAMM - 5 and EXAMM - 6 have a separate learned-impulse switch.

## Cannonball mode

In **any of the 17 scenes**, press **B** or choose **Cannonball** at the top. Orbit with right drag or the arrows. Click a point in the tray to launch a ball from that view, or press **Space** to aim at the centre. Hold either control to repeat indefinitely. Each new launch replaces the previous ball. Press **B** again for the scoop. The litter keeps its current shape until you reset it with **R**.

Talus responds through its CPU height field. Grain, the local TRACE model and EXAMM - 1 through 12 use an explicit sphere contact step with their original grain solvers. EXAMM - 13 and 14 also feed the sphere surface to its learned contact model. All three EXAMM - 10 variants are available. These experimental responses have no physical impact calibration.

[Talus](Approaches/01-Talus/Impact/README.md) · [Earlier GPU solvers](Approaches/Impact/README.md) · [EXAMM - 13](Approaches/16-EXAMM-13/Impact/README.md) · [Rendered impact](Approaches/16-EXAMM-13/Impact/Impact.png)

## First scoop

1. Hold the left mouse button over the litter. Drag slowly toward the open edge of the scoop and release. The scoop rises automatically.
2. Hold Space to shake the basket. Hold T to pour the rest back.
3. Open Settings with Tab. Try 21 slats, close Settings and repeat. The openings shrink from 5.38 mm at 12 slats to 1.95 mm at 21 slats.
4. Right-drag to orbit, then zoom with the mouse wheel. Press Home to reset the camera.

| Input | Action |
|---|---|
| Left mouse drag and release | Dig, sweep and lift |
| W A S D | Move relative to the camera |
| Q / E | Lower / raise |
| Z / C and X / V | Turn and tilt the basket |
| Shift | Slow keyboard motion. Shift + wheel changes tool height |
| Space / T | Shake / tip |
| [ / ] | Remove or add a slat |
| Right drag or arrows | Orbit around the tray through 360° |
| Wheel / Home | Zoom / reset view |
| G / H | Toggle a detected gyro / recalibrate while stationary |
| Tab / P / R | Settings / pause / refill |
| Esc | Close Settings, return to scenes, or quit from the main menu |
| 1 / 2 / 3 / 4 | Choose Talus / Grain / EXAMM / EXAMM - 2 from the menu |
| 5 / 6 / 7 / 8 | Choose TRACE / EXAMM - 3 / EXAMM - 4 / EXAMM - 5 from the menu |
| 9 / 0 | Choose EXAMM - 6 / EXAMM - 7 from the menu |
| F1 | Choose EXAMM - 8 from the menu |
| F2 | Choose EXAMM - 9 from the menu |
| F3 | Choose EXAMM - 10 from the menu |
| F4 | Choose EXAMM - 11 from the menu |
| F5 | Choose EXAMM - 12 from the menu |
| F6 | Choose EXAMM - 13 from the menu |
| F7 | Choose EXAMM - 14 from the menu |
| B in any scene | Switch between scoop and cannonball |

## Scene archive

| Scene | Native code and research | What runs |
|---|---|---|
| **01 · Talus** | [Design, sources, tests](Approaches/01-Talus/README.md) | C++ column heights for the settled material and discrete grains in the basket and air. This is the lower-cost baseline. |
| **02 · Grain** | [Design, sources, tests](Approaches/02-Grain/README.md) | C++ and Direct3D 11 compute. All **1,850,398** grains keep their individual radii, positions and velocities. Sleeping grains retain their state. |
| **05 · TRACE** | [Implementation and reference](Approaches/05-TRACE/README.md) | TRACE.dll runs a compact locally trained GRU and two message-passing rounds. The original full-width Sand-3D weights are tested separately on CPU. |
| **03 · EXAMM** | [Solver, measurements and research](Approaches/03-EXAMM/README.md) | EXAMM.dll runs a trained recurrent network and five D3D11 kernels. All **1,850,398** particles are individually simulated. |
| **04 · EXAMM - 2** | [Contact solver, tests and limits](Approaches/04-EXAMM-2/README.md) | EXAMM2.dll uses genome 947, contact history and bounded shear on the full GPU bed. The menu also retains the earlier implementation. |
| **06 · EXAMM - 3** | [Graph and evolved cell](Approaches/06-EXAMM-3/README.md) | EXAMM3.dll combines attention over neighbouring contacts with the evolved recurrent core of genome 947. |
| **07 · EXAMM - 4** | [Training data, evolution and full-bed results](Approaches/07-EXAMM-4/README.md) | EXAMM4.dll pairs a shared recurrent contact model with analytical gravity, rotating grains, a friction limit, rolling resistance and scoop boundaries. |
| **08 · EXAMM - 5** | [Impulse training, checks and results](Approaches/08-EXAMM-5/README.md) | EXAMM5.dll uses a recurrent impulse correction, rolling and shear history and adaptive half or quarter steps around the scoop. |
| **09 · EXAMM - 6** | [Surface learning and Sand tests](Approaches/09-EXAMM-6/README.md) | EXAMM6.dll shares an evolved network across moving tool contacts. Separate Sand research programs test the same weights on the paper datasets. |
| **10 · EXAMM - 7** | [Direct contact graph, data and results](Approaches/10-EXAMM-7/README.md) | EXAMM7.dll predicts grain and wall impulses with fitted friction, acceleration and neighbour weights. Geometry and numerical constraints remain explicit. |
| **11 · EXAMM - 8** | [Learned motion, training audit and benchmarks](Approaches/11-EXAMM-8/README.md) | EXAMM8.dll runs a learned activity classifier on every grain and a recurrent motion network on selected grains. No analytical collision or gravity update follows the prediction. |
| **12 · EXAMM - 9** | [Training, contact transfer and rollout tests](Approaches/12-EXAMM-9/README.md) | EXAMM9.dll predicts shared recurrent motion and passes learned messages between grains and surfaces for three rounds. |
| **13 · EXAMM - 10** | [400 Hz training and motion transfer](Approaches/13-EXAMM-10/README.md) | EXAMM10.dll loads a DEM, MPM or mixed training model with two rounds of learned contact messages. |
| **14 · EXAMM - 11** | [Loss of support and learned motion](Approaches/14-EXAMM-11/README.md) | EXAMM11.dll revisits quiet grains and predicts release, flight and motion transfer at 400 Hz. |
| **15 · EXAMM - 12** | [Recurrent transfer and column motion](Approaches/15-EXAMM-12/README.md) | EXAMM12.dll adds directed contact history, retrains grain motion and learns the response to falling neighbours at 400 Hz. |
| **16 · EXAMM - 13** | [Load transport and release](Approaches/16-EXAMM-13/README.md) | EXAMM13.dll learns a motion-dependent output range for supported grains at 400 Hz. |
| **17 · EXAMM - 14** | [Longer rollout training](Approaches/17-EXAMM-14/README.md) | EXAMM14.dll runs the 432-update litter checkpoint. The Sand study uses separate trained readouts. |

The DLLs own the simulations. Unity passes the scoop pose and displays the resulting positions. The GPU solvers dispatch native Direct3D 11 compute shaders for contact detection, motion and tray and scoop constraints. The litter uses no Unity rigid bodies, colliders or PhysX contact solver.

### Research

[EXAMM - 7 Sand report](Approaches/10-EXAMM-7/Results/Sand/Report.html) · [EXAMM - 7 GPU report](Approaches/10-EXAMM-7/Results/GPU/Report.html) · [EXAMM - 6 on the Sand tests](Approaches/09-EXAMM-6/Results/Sand/Report.html) · [EXAMM - 6 GPU trials](Approaches/09-EXAMM-6/Results/GPU/Report.html)

[EXAMM - 5 vs compact TRACE](Approaches/08-EXAMM-5/Results/GPU/Report.html) · [EXAMM - 5 research](Approaches/08-EXAMM-5/Results/README.md) · [Original substep comparison](Approaches/05-TRACE/Benchmark/results/Report.html) · [Scoop and gravity regression](Research/ScoopWalls/Regression.md)

Open interactive HTML reports locally after cloning the project.

[Full-bed graph study](Approaches/05-TRACE/Benchmark/README.md) · [Contact network training](Approaches/05-TRACE/Training/README.md) · [Official TRACE checkpoint test](Approaches/05-TRACE/Reference/README.md)

[EXAMM under the weight of surrounding litter](Approaches/03-EXAMM/ContactLab/resting/README.md) · [Explore the stack, depth and friction tests](Approaches/03-EXAMM/ContactLab/resting/results/Comparison.html)

[Physics-aware EXAMM selection](Approaches/03-EXAMM/ContactLab/fitness/README.md) · [Interactive search comparison](Approaches/03-EXAMM/ContactLab/fitness/results/Comparison.html) · [Literature review](Approaches/03-EXAMM/ContactLab/fitness/Literature.md)

[Individual contact memory study](Approaches/03-EXAMM/ContactLab/README.md) · [Interactive force and collision comparison](Approaches/03-EXAMM/ContactLab/Comparison.html)

The [dense 3D study](Approaches/04-EXAMM-2/Dense3D/README.md) tests rotating grains and changing neighbours in EXAMM - 2. Open the [offline comparison](Approaches/04-EXAMM-2/Dense3D/results/Comparison.html) to inspect the 3D bed in cross-section, compare scoop paths and review contact memory. Rotation is experimental and the Windows build is unchanged.

The contact study compares two evolved EXAMM networks, a fixed GRU and a spring with friction. It includes GPU replay and 1,024 free-impact simulations. The force networks remain experimental. The EXAMM scene uses the occupancy model described below.

[Machine learning todo list](TODO.md) · [EXAMM research](Research/EXAMM-pilot/README.md) · [Interactive EXAMM comparison](Research/EXAMM-pilot/v2/Comparison.html)

In EXAMM, **Zone** measures the mass of grains whose centres are in the scoop volume. While digging it includes surrounding bed material. **+100 ms** predicts the same quantity six simulation samples ahead. **Local passes** shows the current number of extra contact iterations per eight physics steps. The [second model](Research/EXAMM-pilot/v2/README.md) runs inside EXAMM.dll. Only training runs offline. The interactive chart compares forecasts with simulated observations across 18 recorded strokes.

All scenes use the same 500 × 350 mm tray with 32 mm inside corner radii and a nominal 50 mm layer of dry sodium bentonite. The reference fill is about 8.706 L and 8.358 kg. The count is specific to a coarse sieve distribution and assumed 60% packing. See [measurements and count calculation](Documentation/Measurements.md), [plastic parts and aperture geometry](Documentation/Tooling.md) and [gyro support](Documentation/Gyro.md).

The scope is dry litter. No liquid, clumps, cats or waste are included. The solvers have been exercised with scripted trajectories and mass checks. Real flow rates and friction need a measured comparison with a specific bag and scoop. The tool is kinematic. Its handle can intersect the rim, and some experimental solvers allow penetration of the tray. Very heavy contact loads slow simulated time.

## Project layout

- **Play/** is the locally generated Windows x64 build and is excluded from Git. Keep Sift_Data and the supporting libraries next to Sift.exe.
- **Approaches/** contains one numbered source and research folder per approach plus Shared.h for pose and particle layouts.
- **Assets/StreamingAssets/Approaches/** contains each scene's compiled DLL and any companion data. Unity copies those folders to Play/Sift_Data/StreamingAssets/Approaches. DLL loading uses absolute paths inside this installation.
- **Assets/Scenes/** holds Lab and sixteen simulation scenes. **Assets/Scripts/** provides input, UI, geometry and the native host. **Assets/Resources/** contains the rendering shaders. The Unity project root is this folder.
- **Tools/** contains the native build script. [Development notes](Documentation/Development.md) describe the rebuild, verification and procedure for preserving old approaches.
