# Sift research and development

## 10 · EXAMM - 7

- [x] [Evolve a direct pair model](Approaches/10-EXAMM-7/Evolution/README.md), train the surface response and fit acceleration, effective friction and neighbourhood weights. Test impulse error, spin, static support, histories and CPU to HLSL agreement.
- [x] Package an independent tenth scene and test the full bed. Evaluate the discrete model on all three [Sand protocols](Approaches/10-EXAMM-7/Results/Sand/Report.html). The 30% error target remains open.
- [ ] Train on short packed-bed rollouts with varying support and unloading. Let each contact remember the direction of tangential strain. Track excessive overlap, impulse work, bed height and lost histories. Compare against a matched memory-free decoder.
- [ ] For Sand, fit collective stress and transport on training trajectories with a long-horizon loss and validation-only selection. Compare equal integration budgets, including the 09 continuum approach. Check the 30% accuracy target independently in both dimensions before comparing GPU time against the full TRACE model.

## 09 · EXAMM - 6

- [x] Train from [96 numbered generic plate experiments](Approaches/09-EXAMM-6/Data/README.md). Reserve unseen holes, slot arrangements and motion. Compare three paired searches with and without geometry features.
- [x] Build a ninth native scene. Test its moving surface model on the full bed with learned response on and off. [GPU comparison](Approaches/09-EXAMM-6/Results/GPU/Report.html).
- [x] Check the original Sand test objects, score every 2D and 3D scene with matched controls, and keep both particle and material-point experiments. [Sand results](Approaches/09-EXAMM-6/Results/Sand/Report.html).
- [ ] Measure how much EXAMM can replace in the expensive interior calculation. Train a reduced-step recurrent stress update on training scenes. Freeze the candidate on validation. Compare to the same reduced-step solver with a fixed cell, no cell and the 25-step teacher.
- [ ] Repeat against full TRACE with the same GPU, timing boundaries, warmup and controlled seeds. Require at least 30% lower average position RMSE on each split, then 30% less time with no regression in final shape, energy decay or stability. Check the authors’ 3D deposit projection first.
- [ ] In the full simulation, improve scoop retention and p99 compression on all three strokes. Track tool work and compare against a measured material before making realism claims.

## 08 · EXAMM - 5

- [x] [Train a step-level contact resolver](Approaches/08-EXAMM-5/Evolution/README.md) on 132 numbered 3D fixtures. Compare full, half and quarter intervals, fixed GRUs, analytical impulses and three paired EXAMM seeds with and without a teacher.
- [x] Build the eighth scene, test rotating contacts and static load transmission and run a short [full-size software comparison](Approaches/08-EXAMM-5/README.md).
- [x] Run the [hardware screen](Approaches/08-EXAMM-5/Results/README.md) on five configurations and three strokes. Verify the simulator, empty and sparse dispatches, and whole-bed height. [Explore the comparison](Approaches/08-EXAMM-5/Results/GPU/Report.html).
- [ ] Measure actual memory traffic in the fused contact solve with vendor counters. Repeat the time study with at least six reversed pairs after the mean and geometry targets are within reach.
- [ ] Prioritize work and energy accounting, newly forming contacts and sustained pressure in real scoop trajectories. Add a fresh blind bed, matched controls and a direct comparison with measured litter. The 30% TRACE objective remains open.

## 07 · EXAMM - 4

- [x] Index small double-precision training simulations by case, material, seed and split. Train a recurrent teacher, distil through two decreasing EXAMM size budgets and measure each candidate on the GPU. [Experiment and limits](Approaches/07-EXAMM-4/README.md).
- [x] Ship the small student in its own full-bed GPU scene and compare straight and tilted scoop paths with EXAMM - 2.
- [ ] Add a new blind material family and measure the impulse accumulated over a simulation step. Replay against an equivalent DEM interval with changing neighbours, full 3D shear vectors, contact birth history and work done by the scoop. Compare the structured head with and without teacher targets on multiple EXAMM seeds.
- [ ] Profile actual device memory traffic and isolate the costs of contact lookup, spin, history transport and recurrent inference. Test adaptive scoop substeps against severe overlap at matched GPU time.

## 05 · TRACE and 06 · EXAMM - 3

- [x] Build separate graph solver DLLs and menu entries using contact attention, recurrent state and message passing. Check both against PyTorch and run an [independent full-width Sand-3D reference](Approaches/05-TRACE/Reference/README.md).
- [x] Compare the three scenes on identical full-bed inputs with and without smaller local scoop steps in the two new scenes. [Measurements and limits](Approaches/05-TRACE/Benchmark/README.md)
- [ ] Repeat over independently poured beds, slat counts and speeds. Investigate the remaining extreme pairs on the turning stroke. Measure tool work, spin, angular momentum and drift over longer holds.
- [ ] Compare matched fixed and evolved cells under the same training budget. Evolve directly on graph trajectories, including shifting loads and moving boundaries. Measure cost per edge separately from scene timing and check the effect of graph width and depth.

## 04 · EXAMM - 2

- [x] Ship contact genome 947 and a bounded shear response in a separate [GPU solver](Approaches/04-EXAMM-2/README.md). Preserve the original EXAMM, Grain and Talus.
- [x] Compare CPU and GPU outputs and exercise the same scoop, hold, slat changes, reset and scene reload path with both EXAMM DLLs.
- [x] Test rotating 3D grains with changing neighbours in the full bed. Compare persistent, projected and cleared histories. Audit contact identity, spin, GPU time and residual overlap. [Measurements](Approaches/04-EXAMM-2/Dense3D/README.md) · [Interactive comparison](Approaches/04-EXAMM-2/Dense3D/results/Comparison.html).
- [x] Carry the compression investigation into the two graph scenes with local half steps and interpolated tool motion. Keep 04 frozen for comparison.
- [ ] Train at the simulation timestep after fixing compression. Account for tool and wall torque, per-grain angular momentum, stored elastic energy, fixture work and response under a measured external load. Measure cache and dispatch costs independently.

## 03 · Machine learning with the full GPU simulation

- [x] Investigate [TRACE](https://arxiv.org/html/2609.02991v2), evolve two shared contact networks with EXAMM, benchmark against a fixed GRU and analytical law on the GPU, and check free impacts with spin. [Data, method and limitations](Approaches/03-EXAMM/ContactLab/README.md).
- [x] Run [paired EXAMM searches](Approaches/03-EXAMM/ContactLab/fitness/README.md) using energy, penetration, separation stability and measured GPU cost in evolutionary selection. Evaluate frozen winners on new impacts and sustained compression. Review [related work](Approaches/03-EXAMM/ContactLab/fitness/Literature.md).
- [x] Add sustained loads to EXAMM selection. Compare direct forces, learned stiffness and constrained shear on changing stacks, depth loads, long holds and a moving 28-grain bed. [Study](Approaches/03-EXAMM/ContactLab/resting/README.md) · [Interactive report](Approaches/03-EXAMM/ContactLab/resting/results/Comparison.html).
- [ ] Include the bounded shear response and its GPU cost inside evolution. Compare a fixed LSTM, an analytical normal response with learned shear memory and an energy-bounded contact law. Check contact identity, force and torque continuity under 3D rotations in fresh dense packings. Calibrate against measured litter before relying on the simulator as a physical predictor.

**The third scene preserves [EXAMM.dll](Approaches/03-EXAMM/README.md).** Its network schedules extra collision work near the scoop. The next contact solver has its own [EXAMM - 2 scene](Approaches/04-EXAMM-2/README.md). Both use the full GPU bed.

- [x] Review [Wang et al., Machine Learning Aided Modeling of Granular Materials](https://link.springer.com/article/10.1007/s11831-024-10199-z). Sections 3.3–3.4 motivate two separate investigations, learning contact response and predicting particle motion. Compare the effects of boundary geometry, neglected rotation and errors over long trajectories.
- [x] Pull [EXAMM](https://github.com/travisdesell/exact), record the revision and test search time separately from prediction time.
- [x] Generate [twelve all-particle GPU recordings](Research/EXAMM-pilot/GrainData.md), split by complete scoop strokes and fit a small experimental model. See [results and limitations](Research/EXAMM-pilot/README.md) and the [interactive comparison](Research/EXAMM-pilot/results/Comparison.html).
- [x] Challenge the original model with [six more motions](Research/EXAMM-pilot/evaluation/README.md). Generate [30 more trajectories](Research/EXAMM-pilot/diverse/README.md) and train [a residual model](Research/EXAMM-pilot/v2/README.md). Verify streaming output against upstream EXAMM and score the four blind trajectories once the architecture is fixed.
- [x] Ship EXAMM as its own numbered source folder, scene and DLL. Compute occupancy with a seven-bin GPU histogram, bound readback lag, and check that the simulator can change scenes repeatedly. Compare adaptive passes with disabled and two fixed schedules using the same physical response.
- [ ] Reduce heavy compression around the leading edge. Try smaller local substeps with a matching moving-tool interpolation. Track worst overlap, predicted vs actual occupancy, deep pairs per 1,000 grains, GPU time, and velocity spikes across several speeds and slat counts. Test a simple speed-based schedule with the same work budget.
- [ ] Calibrate Grain against physical dry-litter tests. Sieve and weigh a specific bag, measure poured density and repose angle, then record drain curves at several known gaps. Repeat with different fill depths. Reserve separate trials to check the fitted parameters.
- [ ] Record independent packings, freehand strokes, different yaw and lateral sweeps, shakes, abrupt reversals, slat changes, overfilled scoops and partial digs. Split by packing and motion family. Collect size-resolved crossing counts through the real apertures and supported mass after lifting clear. Preserve raw Sift trajectories separately from physical measurements.
- [ ] For EXAMM, compare cumulative discharge, occupancy change and size-resolved rates against simple baselines. Enforce valid ranges. Score steady drainage and fast transitions separately. Test sustained motion with persistent recurrent state, including delayed edges. A forecast that requires the true current mass cannot by itself replace the physical solver.
- [ ] For local particle learning, export short neighbour histories and collision targets for grains near moving slats. Include radius, relative velocity, surface normal, gap, wall motion and contact history. Compare a batched GPU contact correction with a boundary-aware graph model. Continue simulating the complete bed. Measure frame time, memory, mass error, pile shape, flow and stability on long unseen runs.
- [ ] Profile the complete interactive frame, including delayed observations and fence time. Compare with Grain on the same hardware under identical input. Test for session drift during long stationary drains and repeated partial digs. Review upstream reuse terms before distributing training tools.
