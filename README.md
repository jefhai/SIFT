# Sift

Open **Play/Sift.exe** on Windows. Choose **0** for [**EXAMM - 7**](Approaches/10-EXAMM-7/README.md), **9** for [**EXAMM - 6**](Approaches/09-EXAMM-6/README.md), **8** for [**EXAMM - 5**](Approaches/08-EXAMM-5/README.md), **7** for [**EXAMM - 4**](Approaches/07-EXAMM-4/README.md), **5** for **TRACE**, **6** for **EXAMM - 3**, or **Enter / 4** for **EXAMM - 2**. Press **Esc** to compare another scene in the same player. Every entry starts a fresh bed and clears model history. The slat preference carries over.

[EXAMM - 7 on the TRACE paper tests](Approaches/10-EXAMM-7/Results/Sand/Report.html) · [Three scoop strokes](Approaches/10-EXAMM-7/Results/GPU/Report.html) · [What the new network learned and where it fails](Approaches/10-EXAMM-7/Results/README.md)

[EXAMM - 6 on the TRACE paper tests](Approaches/09-EXAMM-6/Results/Sand/Report.html) · [Full-bed GPU trials](Approaches/09-EXAMM-6/Results/GPU/Report.html)

[Explore EXAMM - 5 vs compact TRACE](Approaches/08-EXAMM-5/Results/GPU/Report.html) · [Research findings and limits](Approaches/08-EXAMM-5/Results/README.md)

EXAMM - 7, EXAMM - 6, EXAMM - 5 and the two experimental graph scenes start with **Scoop substeps** on **Auto**. Press **Tab** and switch that setting to **Off** to try a single physics step instead. EXAMM - 5 and EXAMM - 6 also have a **Learned impulses** switch for an analytical control. In EXAMM - 7 the **Neighbour attention** switch changes only how the model weights simultaneous contacts. Use R after switching to start with the same bed. The [original interactive comparison](Approaches/05-TRACE/Benchmark/results/Report.html) shows the same three scoop strokes for both settings and the archived solver.

See the [scoop and gravity regression](Research/ScoopWalls/Regression.md) for the current physics results. Grain and all EXAMM scenes use the revised rail and support constraints. EXAMM - 3 also uses analytic gravity. The archived comparison predates these updates. TRACE remains unchanged.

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

## Scene archive

| Scene | Native code and research | What runs |
|---|---|---|
| **10 · EXAMM - 7** | [Direct contact graph, data and results](Approaches/10-EXAMM-7/README.md) | EXAMM7.dll predicts grain and wall impulses with fitted friction, acceleration and neighbour weights. Geometry and numerical constraints remain explicit. |
| **09 · EXAMM - 6** | [Surface learning and Sand tests](Approaches/09-EXAMM-6/README.md) | EXAMM6.dll shares an evolved network across moving tool contacts. Separate Sand research programs test the same weights on the paper datasets. |
| **08 · EXAMM - 5** | [Impulse training, checks and results](Approaches/08-EXAMM-5/README.md) | EXAMM5.dll uses a recurrent impulse correction, rolling and shear history and adaptive half or quarter steps around the scoop. |
| **07 · EXAMM - 4** | [Training data, evolution and full-bed results](Approaches/07-EXAMM-4/README.md) | EXAMM4.dll pairs a shared recurrent contact model with analytical gravity, rotating grains, a friction limit, rolling resistance and scoop boundaries. |
| **06 · EXAMM - 3** | [Graph and evolved cell](Approaches/06-EXAMM-3/README.md) | EXAMM3.dll combines attention over neighbouring contacts with the evolved recurrent core of genome 947. |
| **05 · TRACE** | [Implementation and reference](Approaches/05-TRACE/README.md) | TRACE.dll runs a compact locally trained GRU and two message-passing rounds. The original full-width Sand-3D weights are tested separately on CPU. |
| **04 · EXAMM - 2** | [Contact solver, tests and limits](Approaches/04-EXAMM-2/README.md) | EXAMM2.dll uses genome 947, contact history and bounded shear on the full GPU bed. The menu also retains the earlier implementation. |
| **03 · EXAMM** | [Solver, measurements and research](Approaches/03-EXAMM/README.md) | EXAMM.dll runs a trained recurrent network and five D3D11 kernels. All **1,850,398** particles are individually simulated. |
| **02 · Grain** | [Design, sources, tests](Approaches/02-Grain/README.md) | C++ and Direct3D 11 compute. All **1,850,398** grains keep their individual radii, positions and velocities. Sleeping grains retain their state. |
| **01 · Talus** | [Design, sources, tests](Approaches/01-Talus/README.md) | C++ column heights for the settled material and discrete grains in the basket and air. This is the lower-cost baseline. |

The DLLs own the simulations. Unity passes the scoop pose and displays the resulting positions. The GPU solvers dispatch native Direct3D 11 compute shaders for contact detection, motion and tray and scoop constraints. The litter uses no Unity rigid bodies, colliders or PhysX contact solver.

### Research

[Full-bed graph study](Approaches/05-TRACE/Benchmark/README.md) · [Contact network training](Approaches/05-TRACE/Training/README.md) · [Official TRACE checkpoint test](Approaches/05-TRACE/Reference/README.md)

[EXAMM under the weight of surrounding litter](Approaches/03-EXAMM/ContactLab/resting/README.md) · [Explore the stack, depth and friction tests](Approaches/03-EXAMM/ContactLab/resting/results/Comparison.html)

[Physics-aware EXAMM selection](Approaches/03-EXAMM/ContactLab/fitness/README.md) · [Interactive search comparison](Approaches/03-EXAMM/ContactLab/fitness/results/Comparison.html) · [Literature review](Approaches/03-EXAMM/ContactLab/fitness/Literature.md)

[Individual contact memory study](Approaches/03-EXAMM/ContactLab/README.md) · [Interactive force and collision comparison](Approaches/03-EXAMM/ContactLab/Comparison.html)

The [dense 3D study](Approaches/04-EXAMM-2/Dense3D/README.md) tests rotating grains and changing neighbours in EXAMM - 2. Open the [offline comparison](Approaches/04-EXAMM-2/Dense3D/results/Comparison.html) to inspect the 3D bed in cross-section, compare scoop paths and review contact memory. Rotation is experimental and the playable build is unchanged.

The contact study compares two evolved EXAMM networks, a fixed GRU and a spring with friction. It includes GPU replay and 1,024 free-impact simulations. The force networks remain experimental. The playable EXAMM scene uses the occupancy model described below.

[Machine learning todo list](TODO.md) · [EXAMM research](Research/EXAMM-pilot/README.md) · [Interactive EXAMM comparison](Research/EXAMM-pilot/v2/Comparison.html)

In EXAMM, **Zone** measures the mass of grains whose centres are in the scoop volume. While digging it includes surrounding bed material. **+100 ms** predicts the same quantity six simulation samples ahead. **Local passes** shows the current number of extra contact iterations per eight physics steps. The [second model](Research/EXAMM-pilot/v2/README.md) runs inside EXAMM.dll. Only training runs offline. The interactive chart compares forecasts with simulated observations across 18 recorded strokes.

All scenes use the same 500 × 350 mm tray with 32 mm inside corner radii and a nominal 50 mm layer of dry sodium bentonite. The reference fill is about 8.706 L and 8.358 kg. The count is specific to a coarse sieve distribution and assumed 60% packing. See [measurements and count calculation](Documentation/Measurements.md), [plastic parts and aperture geometry](Documentation/Tooling.md) and [gyro support](Documentation/Gyro.md).

The scope is dry litter. No liquid, clumps, cats or waste are included. The solvers have been exercised with scripted trajectories and mass checks. Real flow rates and friction need a measured comparison with a specific bag and scoop. The tool is kinematic. Its handle can intersect the rim, and the tray contains the litter even above the visible lip. Very heavy contact loads slow simulated time.

## Project layout

- **Play/** is the runnable Windows x64 build. Keep Sift_Data and the supporting libraries next to Sift.exe.
- **Approaches/** contains one numbered source and research folder per approach plus Shared.h for pose and particle layouts.
- **Assets/StreamingAssets/Approaches/** contains each scene's compiled DLL and any companion data. Unity copies those folders to Play/Sift_Data/StreamingAssets/Approaches. DLL loading uses absolute paths inside this installation.
- **Assets/Scenes/** holds Lab and eight simulation scenes. **Assets/Scripts/** provides input, UI, geometry and the native host. **Assets/Resources/** contains the rendering shaders. The Unity project root is this folder.
- **Tools/** contains the native build script. [Development notes](Documentation/Development.md) describe the rebuild, verification and procedure for preserving old approaches.
