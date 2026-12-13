# 05 · TRACE

Choose **5** on the Sift menu. The Unity scene is TRACE.unity and the native solver is TRACE.dll. Press **Tab** to switch **Scoop substeps** between Auto and Off. The scene opens with Auto. Returning to the menu releases this bed. The original EXAMM - 2 remains on **4**.

[Compare the full-bed runs](Benchmark/results/Report.html) · [Measurements](Benchmark/README.md) · [EXAMM - 3](../06-EXAMM-3/README.md)

## What is reproduced

This is a **compact implementation of the architecture in [Zhou et al., TRACE v2](https://arxiv.org/html/2609.02991v2)**. The persistent pair identity, learned initialization, incident-contact attention, GRU, repeated message passing, two decoders, force constraints and semi-implicit update follow sections 2.2–2.6. The runtime is a local adaptation to bentonite spheres and a moving scoop. A separate [CPU reference](Reference/README.md) loads the authors' actual [Sand-3D checkpoint](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/checkpoints/sand3d/trace_3d_final.pt) and tests history, separation and order changes on 18 particles.

| Choice | Published Sand-3D reference | SIFT’s compact TRACE |
|---|---|---|
| Latent channels / memory / rounds | 128 / 16 / 8 | 4 / 4 / 2 |
| Weights | Authors' checkpoint | Sift-trained GRU and graph layers |
| Particle representation | MPM samples and uniform nominal radius | 1,850,398 persistent spheres, seven radii, mass from density |
| Contact graph | Published Sand-3D neighbourhood | Active pairs within 1.04 times their combined radii |
| Training | Sand trajectories, including rollout fine-tuning | Synthetic DEM accelerations. The tested fine-tuning run did not improve held-out error |
| Environment | Confining box | Moving 12-slat test scoop, selectable slat count and rounded tray |

For scale, just one 128-float embedding per directed contact at the initial bed's 3,883,990 overlapping unordered pairs would take 3.70 GiB. That excludes the skin, memories, node features, scratch buffers and rendering. Sift uses smaller dimensions, two passes and sleeping to keep the full population in the simulator. The [reference notes](Reference/README.md) cover additional differences between the upstream implementation and the paper equations, including feature normalization and reverse-edge encoding. The recorded full-bed timings apply only to the packaged DLLs.

## Physics path

The Unity host loads the DLL by path, creates the render buffer, sends the prescribed scoop pose and requests steps. [GraphScene.h](GraphScene.h) owns a separate native state for each loaded world. The solver dispatches [Graph.hlsl](Graph.hlsl) directly through D3D11. It uses no Unity physics bodies or collision queries. Python and PyTorch run offline only.

1. **IndexNodes** updates wake state, encodes active grains and inserts their IDs into the spatial grid. Sleeping grains retain their positions and participate in collision projection. Sustained contact with a sleeper can wake it for the next graph. A sleeping owner's previous graph history expires.
2. **Encode** constructs canonical pair features from relative position, velocity and distance. It computes the attention logit from the learned query and key, pools values over incident edges and writes per-grain context. For numerical stability the deployed exponential clamps scores to ±30.
3. **Memory** finds the previous state by neighbour ID or calls InitNet for a new edge. The GRU reads the edge latent and the mean of its two endpoint contexts. The first message block uses both node latents, the current edge embedding and the updated memory. The force head decodes softplus normal magnitude, raw shear and bounded friction. Tangential projection and Coulomb limiting precede application with opposite signs.
4. **Advance** applies the second message block and external acceleration decoder. It combines this result with total pair force divided by particle mass, updates velocity and drifts the centre. The graph produces motion directly. The legacy occupancy estimate serves only as a HUD forecast.
5. **Neighbours and Project** rebuild geometry from the drifted positions and apply a simultaneous overlap correction and the tray and scoop constraints. The kinematic tool and slat primitives are shared with [the archived solver](../03-EXAMM/Contacts.hlsl). Caps, drag, a limited correction to velocity and a quiet-load support rule mitigate drift. These SIFT-specific stabilizers affect settling and energy. Neither graph scene currently integrates per-grain spin or conserves mechanical energy exactly.

The graph duplicates canonical edges for two directed gathers. This avoids a concurrent floating-point scatter. Each owner has a linked list of pages of four contacts. The [layout](Layout.h) reserves about 884.74 MiB for headers, two alternating banks, node latents and force scratch. The HUD reports directed evaluations and the fraction matching a prior ID. Allocation failures omit those edges and are counted. None occurred in the matched runs. A short [compiled graph replay](Parity/README.md) checks IDs, recurrent values, acceleration, velocity and predicted position before the geometric correction.

## Local half steps

A nominal tick lasts 1/480 s. Auto activates when the pose is changing and a conservative estimate of the lower lip reaches below 60 mm. An oriented region measuring 136 × 80 × 156 mm surrounds the basket. Membership stays fixed during the tick. Inside that region two 1/960 s updates use the midpoint and end pose of the moving scoop. Each advances velocity and position, rebuilds neighbour geometry and projects against the tool and grains. The second grid includes nearby outside grains as a halo. Outside the region grains complete one full step.

Graph inference runs once per nominal tick. Both local updates reuse the same predicted acceleration. The second projection can respond to fresh neighbours while recurrent state waits for the next nominal tick. This compromises time resolution at the region boundary. It keeps the extra work concentrated near the basket. The extra step count covers split ticks in the last group of eight. This schedule is deterministic for a given input path and independent of the occupancy forecast.

## Reproduce

From the project root run `./Tools/Build-Graph.ps1 -Compiler clang++.exe -Check` to rebuild both DLLs and the shipped shaders, then follow the [Windows build instructions](../../Documentation/Development.md). The [training scripts](Training/README.md), [numerical tests](Parity/README.md) and [benchmark procedure](Benchmark/Methods.md) are independent of the Unity build.
