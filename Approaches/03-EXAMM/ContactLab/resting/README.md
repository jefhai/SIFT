# EXAMM under sustained litter loads

**A small contact model held the weight of the grains above it through loading and unloading.** The largest improvement came from separating the two jobs of a contact. EXAMM estimates how strongly compressed grains push apart. A stored shear displacement resists sideways drift and the model influences sliding resistance. The analytical spring and friction constraints account for much of the improvement.

[Explore the interactive comparison](results/Comparison.html) · [Methods and reproduction](Methods.md) · [All model scores](results/comparison.csv) · [Selection logs](results/summary.csv)

## What changed

The [previous search](../fitness/README.md) rewarded accurate impacts and lower measured GPU cost. A direct force prediction could still have a small offset at rest. A 1.09 mm grain weighs about 10.7 µN. A normal force error of just 0.001 in network units represents 32 µN, enough to lift that grain.

This experiment added [preloaded training contacts](Preload.md) and scored every candidate on eight 16 ms load histories. It evolved 1,000 candidates per condition for each of three seeds. The two conditions used the same training cases, physical ranking rule and compute budget in candidates.

- **Direct force** predicts the normal force and shear. It struggled to settle under its own predictions.
- **Stiffness** learns an effective normal stiffness and predicts shear. The normal contact law rules out a constant lifting force at zero compression and zero velocity. All three winners carried the stacked grains. None held the friction fixture.
- **Shear memory** uses the same three frozen stiffness winners with one extra float per contact. A tangential spring carries static load. The network chooses a force within a bounded damping range. This intervention was added after training. The search did not learn that memory rule.

## Results

Each column combines three frozen models. They share the same scenarios. The counts measure repeatability across three searches and do not represent independent physical experiments. The previous column uses the three physics-ranked models from the earlier study.

| Check | Previous | Direct force | Stiffness | Shear memory |
|---|---:|---:|---:|---:|
| Original pairs settled, out of 144 | 46 | 34 | 144 | 144 |
| Depth loads settled, out of 168 | 12 | 12 | 168 | 168 |
| Stacked layer checks passed, out of 135 | 0 | 2 | 135 | 135 |
| Three-support checks passed, out of 36 | 4 | 33 | 36 | 36 |
| Friction checks passed, out of 45 | 0 | 0 | 0 | 45 |
| Energy gains in 384 free impacts | 11 | 25 | 2 | 0 |
| Median of three GPU times, µs per 131,072 slots | 5.835 | 4.672 | 5.145 | 5.426 |

On the [depth and original loads](results/loads.csv) the three stiffness models averaged **1.13%** relative RMS compression error and peaked at **5.89%**. The fixed 205 N/m control, with analytical shear, passed just 21 of 104 pairs and 5 of 45 layer checks. The analytical reference passed all. Stiffness is already a material input, so this is a test of how to represent and constrain a known law. It does not establish a learning advantage over computing that law directly.

### Where the weight goes

The [six-grain column](Columns.md) weighs 551.04 µN. At the bottom of this column the model from seed 5167 gave these readings from the last 8 ms of each phase.

| Phase | Required support, µN | Measured support, µN | Compression, µm |
|---|---:|---:|---:|
| Gravity | 551.04 | 550.93 | 2.171 |
| Additional top load equal to column weight | 1,102.07 | 1,102.26 | 4.345 |
| Extra load removed | 551.04 | 550.82 | 2.171 |

Across all 135 layer checks with shear memory, the worst RMS support error was 0.894% and the worst compression error was 6.81%. Three fixed neighbours also supported a moving grain in the [three-dimensional pocket test](Pocket.md). Its normal reactions isolate load sharing. The [friction test](Incline.md) checks sideways slip, gravity and spin between two plates.

### Creep and moving neighbours

All three exported models completed six additional **two-second holds** each. Every run used one million successive steps. Mean position in the final 8 ms matched the mean at 100 ms to recorded precision. The worst displacement error versus the analytical equilibrium was 2.24%. These [long checks](results/creep.csv) use double precision and ideal fixed supports. They do not measure real material creep.

The [28-grain bed](Bed.md) is a separate planar drop with changing neighbours, friction and spin. With shear memory, kinetic energy fell from about 253 nJ in the first 10 ms to 2.57–3.50 nJ in the last 10 ms. No grains escaped. Average floor reaction in that last window was 99.68–101.98% of the bed's weight. The bed was still moving at 80 ms. The reference itself is sensitive to timestep, so a lower final energy alone cannot establish higher accuracy.

### Which model to carry forward

**Seed 5167, genome 947** had the lowest selection loss among the three stiffness winners. Its [C++ export](results/slope-5167/Model.h) needs the [shear wrapper](Stick.h). The [fused replay shader](results/slope-5167/Resolved.hlsl) uses 16 bytes of persistent state per pair. It measured 5.104 µs per 131,072 contact slots. The earlier [analytical benchmark](../gpu/README.md) used 4 bytes and measured 3.52 µs in a separate run. No speedup over that reference is established.

**This work stays inside the EXAMM approach.** The GPU completed the [8,000-step pair simulations](results/gpu_loads.csv) with the same settle decisions as C++ across all 1,248 model-case combinations. Coupled stacks, plate friction, the moving bed and long holds ran on the CPU. These experiments use 2 µs steps. The playable [EXAMM scene](../../README.md) advances at 1/480 s and retains its existing solver for all 1,850,398 grains. Substituting this force kernel directly would change the integration interval by a factor of roughly 1,042.

Next, evaluate the shear constraints inside evolution, compare a purely analytical law under identical dispatch conditions, and test stable pair identity and rotating 3D slip histories in independently initialized dense packs. The current material parameters are synthetic. Measured compression and shear curves from actual litter are still needed.
