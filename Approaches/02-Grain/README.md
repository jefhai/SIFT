# 02 · Grain

The current GPU kernels use [tapered scoop contacts and bounded support](../../Research/ScoopWalls/Regression.md). Earlier measurements below describe the original build at `aaa92d75`.

**Grain.dll** runs a three-dimensional particle solver on the GPU. The Windows host passes a D3D11 buffer and the requested pose of the basket. Native C++ owns the resources, substeps and contact dispatches. Each of the **1,850,398** entries has its own persistent index, position, radius, velocity and sleep history. A single procedural draw presents the particles. The main menu uses just the upper 398,000 positions of the initial bed for its stationary preview.

## Evidence and assumptions

- The [fill calculation](../../Documentation/Measurements.md) combines a [published 500 × 350 × 50 mm test condition](https://www.jstage.jst.go.jp/article/jvms/87/6/87_24-0468/_pdf/-char/en#page=2) with the [seven sieve fractions of natural sodium bentonite](https://patents.google.com/patent/US5775259A/en) in example 7, Table 7. Number shares are weighted by inverse grain volume. The [bulk-density reference](https://patents.google.com/patent/EP2040534B1/en) is a separate product. A 60% solid fraction gives an implied particle density of 1,600 kg/m³.
- [Macklin et al., Unified Particle Physics for Real-Time Applications](https://henriquetmaia.github.io/pdf/papers/macklin2014.pdf) motivates parallel positional contact projections and frictional resistance. Grain uses a simplified Jacobi update and a separate velocity impulse. It does not reproduce the paper's complete solver.
- [GPU Gems 3, chapter 32](https://developer.nvidia.com/gpugems/gpugems3/part-v-physics-simulation/chapter-32-broad-phase-collision-detection-cuda) describes why spatial subdivision reduces candidate pairs. Here each point occupies one cell in a linked grid rebuilt on the GPU, with exact sphere checks after pruning.
- The [tray and tool dimensions](../../Documentation/Tooling.md) describe the original model and size references. Each gap has width 109/(n + 1) − 3 mm. Measured friction, angularity and restitution for this particular pair of plastics and litter were unavailable. All contact constants below are numerical choices requiring calibration.

## Algorithm

1. In [Grain.cpp](Grain.cpp), the packing utility assigns counts by rounded cumulative class volume. It shuffles the seven radii with seed 3931, staggers the seed points and adds submillimetre jitter. It relaxes overlaps with 240 zero-gravity projections. The resulting Bed.bin is an array of 16-byte float4 records. Initial grains are asleep. No runtime excavation spawns new material.
2. A fixed step spans 1/480 s. The controller caps work at ten substeps per displayed frame. Under sustained load the simulation slows. Basket poses are interpolated across those steps. [Contacts.hlsl](Contacts.hlsl) predicts motion with 9.80665 m/s² of gravity. A moving lip, slat, cheek or back wakes grains nearby. Contacts propagate wake requests, including when support recedes.
3. The grid contains 164 × 116 × 104 cells with a 3.10 mm pitch. Each particle searches the cell bounds of its radius plus the largest possible model radius. Contacts use relative velocity and inverse mass weighting, with mass proportional to r³. Normal impulse includes a separation bias. Tangential impulse is limited by 0.56 times the normal load. Grain and plastic collisions use different friction, with 0.38 on the scoop.
4. Local-space sphere versus solid-box projections cover individual slats, both solid ends, centre brace, tapered sides and back. Velocity is resolved relative to the moving surface, including rotation. The rounded tray confines the spheres horizontally and the bottom applies friction. Supported grains receive an approximate vertical reaction to reduce artificial compaction. Grains below 68 mm can sleep after 20 quiet supported steps. The grid and display retain their records.
5. Native code queues work using Unity's [render-thread plugin mechanism](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Rendering.CommandBuffer.IssuePluginEventAndData.html) and the [native buffer pointer](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/ComputeBuffer.GetNativeBufferPtr.html). The solve stays on the GPU. Only the regression mode reads the entire population back into managed memory.

## Checks on the RTX 5070 Ti

The native benchmark drives the same dig, push, lift, drain and tip trajectory for each setting. Each reported frame contains eight solver substeps. The threshold counts every centre above 75 mm, including grains falling through the slots. These are not measurements of basket mass. The drain interval lasts 0.70 s.

| Slats | Gap | Above threshold after lift | After drain | Mean solver time during lift |
|---:|---:|---:|---:|---:|
| 5 | 15.17 mm | 29,196 | 17,713 | 24.83 ms |
| 12 | 5.38 mm | 29,666 | 18,605 | 25.18 ms |
| 23 | 1.54 mm | 58,345 | 50,339 | 20.30 ms |

For 12 slats, rest averaged 3.12 ms per eight steps. These times include a synchronization and readback per phase, excluding UI and drawing. Every stage checked all particle radii, finite centres and bounding limits. Summed mass was 8.357807 kg throughout. Native atomics can change the order of floating-point operations across runs. See [the test logs](tests/) for complete measurements.

From the root directory, run `./Tools/Build-Native.ps1 -Check` with a MinGW-w64 compiler. After the build, `./Temp/SiftTools/Bake.exe ./Assets/StreamingAssets/Approaches/02-Grain check 23` runs the narrow-gap trial. Omit the word check and final argument only when deliberately regenerating Bed.bin. Rebuilding shaders or the bed requires updating the Unity player too.

## Limits and calibration

The later [EXAMM contact audit](../03-EXAMM/README.md) reproduced this response with extra projections switched off. It found **substantial local overlap** during fast forced compression of the bed. Mass checks alone cannot establish contact accuracy.

This is an interactive dry-grain approximation. A single parallel contact iteration permits overlap, especially in a compressed bed. The solver uses spheres, linear damping, capped velocities (0.71 m/s during contacts and 1.24 m/s in free flight), a support heuristic and no angular degrees of freedom. Small arches may persist or collapse early. Particle graphics use irregular shaded billboards. Grain compaction, tilt response and discharge rates have not been validated against physical pours. The horizontal containment extends above the visible rim. The handle has no contact geometry. No liquid absorption, clumping or dust is simulated.

A useful physical validation would use a weighed, sieved sample, measure its poured bulk volume and repose angle, then weigh retained mass after one fixed-speed lift at three aperture widths. Use separate trials to fit friction and to check the resulting predictions.
