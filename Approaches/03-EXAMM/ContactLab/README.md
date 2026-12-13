# Neuroevolution of recurrent contact resolvers for granular dynamics

**Latest experiment.** [Resting contacts under the weight of surrounding litter](resting/README.md) adds loading and unloading to the research program. The three stiffness models with bounded shear memory passed 135 stacked layer checks and 18 two-second holds. [Inspect individual layers, depth loads and GPU costs](resting/results/Comparison.html).

## Original contact study

**A smaller, faster contact network was feasible. Stability remains the obstacle.** EXAMM found a 137-parameter network with 28 bytes of GPU state per pair. On this GPU its inference took about 39% less time than a 12-unit GRU. Its predicted tangential force was less accurate, and 16 of 128 simulated collisions gained energy. The analytical reference took about half the time of the faster learned model.

[Explore the paired contacts and free collisions](Comparison.html) · [Return to the EXAMM solver](../README.md)

These experiments are part of approach 03. They use standalone test programs. The released DLL uses the 100 ms occupancy forecast to schedule local GPU projections. The experimental force outputs stay outside the simulator.

## What the papers establish

- [TRACE, Zhou et al., September 2026, version 2](https://arxiv.org/html/2609.02991v2) keeps memory on contact edges, uses a GRU with information from neighbouring contacts and applies equal and opposite interaction forces. Table 5 reports roughly 12.2× in 2D and 8.9× in 3D versus its material point method reference on an RTX 4090. Its 3D sand data contain 4,391–19,762 particles per scene. Neither the speedups nor the reference solver transfer directly to Sift's 1,850,398 individual spheres.
- [Ororbia, ElSaid and Desell, GECCO 2019](https://www.se.rit.edu/~travis/papers/2019_gecco_examm.pdf) describe evolving recurrent architectures using several memory types. This local [EXACT checkout](../../../Research/exact/) supplied the threaded EXAMM implementation. Searches here allowed simple tanh, UGRNN, MGU, GRU and delta cells. An LSTM comparison remains open.
- [Wang et al., granular machine learning review](https://link.springer.com/article/10.1007/s11831-024-10199-z), [learned multi-particle interaction forces](https://www.sciencedirect.com/science/article/pii/S167420012400227X) and [NeuralDEM](https://www.nature.com/articles/s42005-025-02342-4) give relevant context. A targeted search for EXAMM, neuroevolution, contact memory and granular force prediction did not establish priority. A systematic review would be needed to support a novelty claim.

## A controlled test of memory

The [reference generator](reference/README.md) created 52 prescribed contacts, each lasting 64 steps of 2 µs. Mirrored pairs stay together in training, validation or test. Each pair shares a single set of network weights across the two histories but gets independent recurrent state. Eleven features encode the radii, reduced mass, compression, approach speed, surface slip including spin, normal and tangential stiffnesses, damping ratios and friction. Network outputs are normal and signed tangential force. Torque follows from force at a common contact point. The analytical teacher stores elastic shear displacement privately.

Try pair 1 in [the interactive plot](Comparison.html). At step 32 the two input rows are identical and the analytical tangential forces are −2.427 and +2.427 mN. A memoryless function must return the same answer for both. Across the matched window on the test set, even the best such function would have at least 1.098 mN mean absolute error. The fixed GRU reached 0.521 mN, EXAMM 955 reached 0.620 mN and EXAMM 965 reached 0.687 mN. All three learned useful history. This test uses one tangential axis. It omits TRACE's graph attention and the changing neighbourhood of a packed bed.

## Cost, accuracy and stability

The GPU column is the median time per update of 131,072 resident contact slots replaying eight distinct input histories. Force errors are mean absolute deviations over the 512 held-out rows. The final column comes from **separate free impacts** with friction and normal bounds enforced. Timed-out impacts have no exit energy.

| Resolver | Parameters | GPU state | GPU µs | Normal / shear error, mN | Energy gains / exits |
|---|---:|---:|---:|---:|---:|
| Analytical | — | 4 B | 3.52 | Reference | 0 / 128 |
| [Fixed GRU](gru/README.md) | 890 | 48 B | 11.03 | 0.326 / 0.372 | 0 / 128 |
| [EXAMM 955](evolution/README.md) | 72 | 144 B | 7.53 | 0.586 / 0.513 | 1 / 121 |
| [EXAMM 965](short/README.md) | 137 | 28 B | 6.78 | 0.249 / 0.518 | 16 / 128 |

For the second search, limiting explicit delays to one step let the exporter reuse hidden states and recompute static features. This reduced per-pair memory even though the graph had more parameters. Both studies selected winners by validation force loss within three runs. Candidate 955 timed out seven times. The largest gain for 965 was 46.43%. The CPU runs conserved linear and angular momentum to within numerical precision. Conserving momentum alone did not ensure realistic energy loss.

**The most accurate learned combination on free impacts was analytical normal force with GRU shear.** Mean outgoing velocity error was 0.01037 m/s. An extra dissipative guard on EXAMM 965 shear with analytical normal force reduced that variant's error from 0.02070 to 0.01574 m/s with zero observed energy gains. It constrained about 39% of contact steps and removed elastic shear recoil. This exploratory change used the same evaluation impacts. It needs independent validation.

Read the [GPU benchmark](gpu/README.md) for timing exclusions and [closed-loop audit](rollout/README.md) for all eight configurations. The 128 impacts comprise 64 independent parameter choices and their mirrored counterparts. The microsecond-scale training law cannot be applied directly at the simulator’s timestep, roughly 1,042 times longer. A complete speed comparison would include pair tracking, feature extraction, integration, and the physical time advanced per step.

## Follow-up study

The [paired selection experiment](fitness/README.md) implements collision and GPU costs inside EXAMM. It includes an [interactive comparison](fitness/results/Comparison.html), a [sustained-load check](fitness/Sustained.md) and an [expanded literature review](fitness/Literature.md).

## Remaining research

1. Keep an analytical normal response and evolve the tangential state update with a bounded elastic energy reservoir. Derive torque from equal and opposite pair forces. Test memory retention through rotations, slip reversals, contact death and re-entry with reversed storage order.
2. Compare the [sustained-load objective](resting/Methods.md) against hard admissibility constraints and a Pareto search. Include the bounded shear response in selection, then validate whole contact chains. Reserve fresh configurations for testing.
3. Add independently seeded 3D packs and held-out physical pours. Compare fixed GRU, LSTM, analytical and evolved models on matched hardware and step sizes. Check discharge through slats, pile shape and energy drift across many contacts before testing a force model inside the DLL.

## Reproduce

Each linked folder includes its own code, inputs, outputs and commands. Start with the reference contacts, then run the GRU and EXAMM baselines. Use [gpu/Run.ps1](gpu/Run.ps1) to compile the GPU export and verify all predictions. Use [rollout/Collide.cpp](rollout/Collide.cpp) for free impacts. Run `node Report.cjs` here to regenerate the self-contained HTML comparison. Training uses the separate [local pilot build](../../../Research/EXAMM-pilot/README.md).
