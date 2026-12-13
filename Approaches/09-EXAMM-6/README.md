# 09 · EXAMM - 6

[Sand tests from the TRACE paper](Results/Sand/Report.html) · [Full-bed GPU measurements](Results/GPU/Report.html) · [How to interpret both comparisons](Results/README.md)

Open **Play/Sift.exe**, press **9**, then use **Tab** for settings. Switch **Learned impulses** off to keep the same collision detection and apply unit gains. Press **R** after any change for a fresh bed. Use **Esc** to switch approaches. All eight earlier approaches are preserved.

## Research question

Can one evolved contact network transfer to new solids and motions? The deployment target is a moving litter scoop. The paper benchmark is the motion of sand in a stationary box. We test the two separately because the datasets have different materials, dynamics and scales.

| Experiment | Interior | Where EXAMM acts | Comparator |
|---|---|---|---|
| [96 plate simulations](Data/README.md) | Double-precision DEM reference | Direct impulse of a plate on one grain for a recorded interval | Geometry masked in training, unit gains, memory reset |
| [1,850,398-grain simulation](Check/README.md) | Native GPU contacts, grain spin, tangential springs and sleep | Moving scoop on an individual grain | Same DLL with unit gains, substeps off, EXAMM - 5 and compact TRACE |
| [Sand particle transfer](PaperSim.cpp) | CPU sphere approximation of material points | Box faces | Unit gains and published TRACE |
| [Sand material-point transfer](Paper/README.md) | CPU or D3D11 MLS-MPM with a pressure-dependent yield law | Momentum at occupied boundary nodes | Matched CPU unit gains and published TRACE |

The material-point solver is a separate research program. The DLL runs discrete grains. Unity submits tool poses, displays the bed and provides the camera and menu. It never resolves litter contacts.

## What the network learns

[Training fixtures](Data/manifest.csv) span finite planes, holes, slots, lifting, pushing, turning, braking, pitching and rotation. Layout families with diagonal openings or a mix of holes and slots are held out along with a variable-rate motion. The generator never loads a scoop mesh. [EXAMM](Evolution/README.md) evaluates 96 proposals in each of six searches, pairing three seeds with geometry enabled or masked. Selection uses validation errors, work and penetration estimates, rest, state cost and measured compute time.

The deployed [genome](Evolution/Winners/Genome.hlsl) has 63 parameters and two delta-RNN values. Every contact shares its weights. Each active grain keeps its own state for its current tool feature. IDs clear stale memory and never enter the network. The [audit](Evolution/Results/paired.csv) finds an 11.28% lower combined impulse error than the geometry-blinded winner on 30 held-out fixtures, 9.35% on the held-out shape families and 16.56% versus unit gains overall. Resetting memory made a negligible difference. The test does not demonstrate a benefit from recurrence.

### Contact variables at runtime

[Surface.hlsl](Surface.hlsl) reuses analytical basket geometry. The predicted point is projected once before resolving particle neighbours. That displacement gives a normal and an estimate of the starting gap. Signed approach and tangential slip include rigid tool motion and the grain's spin. The normal's vertical component gives inclination. The model also sees angular speed, local opening width, previous neighbour count and summed fractional overlap, radius, friction and elapsed time.

The full vectors stay in the analytical calculation. The scalar inputs lose directional information. Opening width is a clearance estimate based on slat pitch. The contact point, feature ID and gap near corners are approximate. Packing and pressure are proxies from the preceding grain solve. Memory is packed as two half floats and cleared on separation, a feature change or a fresh wake. The history cache reserves one 16-byte record per grain, including the contact key and packing statistics.

The two outputs scale the normal impulse and the magnitude of opposing slip friction. An energy bound limits normal speed. Coulomb friction caps the tangential response and the grain receives the corresponding spin change. The learned correction replaces the stock velocity response on moving contacts. Static supports, gravity, mass and grain pairs remain analytical. Training includes near misses while the solver calls the model only after a measured projection. The network cannot correct missed collisions.

[EXAMM6.cpp](EXAMM6.cpp) and [Contacts.hlsl](Contacts.hlsl) dispatch a compact list of awake grains while retaining all grains in the spatial index. Close to the material the moving tool gets two local steps, increasing to four when the estimated sweep exceeds 0.85 mm in a nominal interval. The program synchronizes crossing pairs with the outer bed. This reduces extreme compression at a cost in GPU time.

## Reproduce

From the Sift project root, build the ninth approach alone with LLVM-MinGW and D3D11. The script validates the saved weights, manifest and shader and uses the archived initial packing. The optional check runs small tests with the D3D11 software backend. Rebuild the simulator using [Development.md](../../Documentation/Development.md) after changing the native assets.

```powershell
./Tools/Build-EXAMM6.ps1 -Compiler clang++.exe -Check
```

See [DEM input generation](Data/README.md), [evolution and ablations](Evolution/README.md), [the paper protocol](Paper/README.md) and [the hardware harness](Check/README.md) for independent reruns. The original sources include [EXAMM](https://www.se.rit.edu/~travis/papers/2019_gecco_examm.pdf), [TRACE v2](https://arxiv.org/html/2609.02991v2) and [the public GNS data](https://github.com/google-deepmind/deepmind-research/tree/master/learning_to_simulate).
