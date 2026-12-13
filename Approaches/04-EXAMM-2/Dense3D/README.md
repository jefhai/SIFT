# EXAMM - 2 · Dense 3D contact test

[Open the offline comparison](results/Comparison.html) · [Trial means](results/comparison.csv) · [Full measurements](results/frames.csv) · [Memory audit](results/trace.csv)

**Keep rotation experimental.** The GPU carried the right history across 740,514 changes of neighbour order in the sample. The rotating model with transported springs took 42.5% more GPU time and its average one-second displacement was 11.6% larger than the baseline model's. The largest geometry failure appeared near the back wall of the scoop in all four variants. The deployed EXAMM - 2 DLL, shader binaries and menu are unchanged.

## Full-bed comparison

The [native harness](Bench.cpp) runs the [scene dispatch loop](../EXAMM2.cpp) on D3D11 using the shipped bed, genome 947, occupancy controller, spatial grid, scoop and adaptive refinement passes. It verifies byte equality between freshly compiled default Predict and Solve and the scene's shipped shaders before testing. All versions use 1,850,398 grains with a total model mass of 8.357807 kg. There is one fixed starting packing. Repetitions measure repeatability of this simulation on the same GPU.

Each run has 244 frames of eight solver steps at 480 Hz, or 4.067 simulated seconds. The 12-slat scoop descends, sweeps, lifts, tips and stays stationary for the final second. Three paths cover a straight dig, a laterally offset dig with changing yaw and a dig from the opposite end. Each has four repeats per model. The starting model rotates through all four positions in the execution order for each path. Every trial starts with fresh state.

| Model | 1 s RMS, mm | Final frame RMS, µm | Final KE, mJ | Spinning grains | GPU seconds |
|---|---:|---:|---:|---:|---:|
| EXAMM - 2 baseline | 0.7408 | 41.40 | 0.06166 | — | 5.726 |
| Spin with transport | 0.8269 | 40.53 | 0.05559 | 166,063 | 8.162 |
| Spin with projection | 0.8247 | 40.92 | 0.05676 | 167,608 | 7.406 |
| Spin with reset | 0.8335 | 40.09 | 0.05665 | 170,504 | 5.962 |

Each value is a mean over 12 runs. RMS is the root mean square of the displacement of each grain centre between two times, including sleeping grains. The 1 s column compares frames 184 and 244. The final frame compares 243 and 244, a 16.67 ms interval. These are endpoint changes. Motion along a returning path can cancel. The mean final kinetic energy includes both translation and rotation where enabled. The spin count uses a 0.001 rad/s threshold. In the transport variant rotation supplied 0.01304 mJ, about 23% of mean final kinetic energy.

| 1 s RMS by path, mm | Straight | Changing yaw | Reverse |
|---|---:|---:|---:|
| Baseline | 0.7595 | 0.7326 | 0.7303 |
| Transport | 0.8174 | 0.7670 | 0.8963 |
| Projection | 0.8186 | 0.8493 | 0.8061 |
| Reset | 0.8099 | 0.8107 | 0.8798 |

Transport lowered one-second displacement in 1 of 12 matched comparisons with the baseline solver, 6 of 12 with projection and 8 of 12 with reset. Against projection its benefit on the changing-yaw path reversed direction on the reverse path. The average final-frame result alone would hide this. None of the rotating variants demonstrates a consistent improvement in settling. The rotation change also affects pickup. The mean number of centres above 75 mm at frame 101 fell from 10,185 to 9,231 with transport. Height is only a proxy for pickup.

The [integrity checks](Check.cjs) passed on 384 snapshots. All retained the original radii and mass, stayed finite and showed zero spinning sleepers. The counters reported no contact allocation overflow. Kinetic energy increased by more than 0.001 mJ over the hold in three trials, baseline turning run 1, transport straight run 4 and projection reverse run 4. Kinetic plus gravitational potential energy did not trigger that warning. Contact energy, tool work, projection, drag and sleep need separate accounting before any energy conservation claim.

The recorded GPU is an NVIDIA GeForce RTX 5070 Ti, driver 621.01. Hardware timestamps bracket each eight-step advance with the renderer detached. They include simulation, adaptive passes and controller copy commands. Compilation, allocation, host analysis, diagnostic readbacks and Unity rendering are outside timing. The controller consumes each observation before the next frame. Reported percentage changes use ratios of group means. The paired ratio columns in the CSV average individual run ratios. These times do not predict rendered frame rates.

## What the GPU remembers

[Contacts.hlsl](../Contacts.hlsl) compiles the experimental path only with `SIFT_DENSE3D`. There are two banks of angular velocities and a packed previous normal per directed contact. The [additional storage](Layout.h) uses about 136.47 MiB beyond the baseline cache. Each active owner finds the preceding tick's record by neighbour ID. That record holds three delayed network values and a three-component elastic displacement. Separation, waking after sleep or missing history starts the contact afresh. This does not preserve strain across sleep.

- **Baseline** uses the shipped projection of elastic displacement into each new tangent plane, without spin.
- **Transport** rotates displacement through the shortest change in contact normal, corrects tangency and length, then applies the mean angular increment about the new normal. Normal vectors use two 16-bit octahedral coordinates. The solver discards both spring and network state on ambiguous turns with normal dot product at most −0.9999.
- **Projection** keeps spin and recurrent state, projects the spring into the new plane and omits twist. Projection may shorten the spring.
- **Reset** keeps spin, performs the ID lookup and writes records, then ignores all prior state on the next tick. A prior ID hit in its counters does not mean memory affected the force. This test clears elastic and network history together. It cannot isolate the network's contribution alone.

The surface slip uses both grains' angular velocities. For spheres with inertia 0.4mr², the two lever arms meet at a common contact point, each scaled by centre distance divided by summed radii. If this scale is a, the tangential inverse mass gains a factor of 1 + 2.5a². The bounded shear impulse changes both translation and spin. The floor supplies a frictional torque. The kinematic scoop, tray sides and extra local position corrections still lack direct spin coupling. Contact damping, independent per-grain relaxation, sleeping and velocity caps remain approximations. The recurrent network is frozen. It was trained at 2 µs and the simulator applies it at about 2,083 µs.

The [rotation routine](Rotation.hlsl) takes its treatment of tilt and common twist from [Kuhn, Suzuki and Daouadji, page 7](https://arxiv.org/pdf/2002.10231#page=7). The [LAMMPS tangential model documentation](https://docs.lammps.org/granular_tangential_models.html) describes spring history and slip limiting. The GPU uses an approximate discrete update with the new normal for twist. The CPU reference uses the mean normal and a smaller step.

## Contact identity under changing neighbours

In a separate transport replay, [Trace.h](Trace.h) follows 96 owners per path through all 1,952 steps, selected using seed 1947 near the planned sweep. The initial selection extends 45 mm in X and 55 mm in Z around the frame-56 scoop centre, with grain heights from 9 to 47 mm. Each directed visit is one owner's interaction with a peer. An independent CPU map joins successive outgoing and incoming values by owner and peer, checks the exact stored spring and packed normal before transport, and verifies fresh inputs on births. Trace storage permits 192 peers per selected owner per step and fails on truncation.

| Path | Visits | Matched previous IDs | Changed order | Returned after gap | Longest history, steps | Errors |
|---|---:|---:|---:|---:|---:|---:|
| Straight | 660,821 | 612,063 | 225,162 | 40,774 | 1,266 | 0 |
| Changing yaw | 997,308 | 928,448 | 267,981 | 61,809 | 597 | 0 |
| Reverse | 823,152 | 764,942 | 247,371 | 51,334 | 1,174 | 0 |

Of 2,481,281 sampled visits, 2,299,929 reused a nonzero spring. The audit saw 153,917 recontacts, 24 resets on wake and no near-reversal resets. The longest contact persisted 2.64 s. This tests state identity on the sample. The [standalone rotation tests](RotationTest.md) additionally exercise 37,056 synthetic visits, packing, curved paths and extreme reversals. See [test output](results/rotation.txt) for the known ambiguity near a half-turn.

## Where the grains overlap

The network depth input clips above 44 µm. In the sampled active region 1,974,900 visits (79.6%) exceeded that value **before** correction. The [independent CPU scan](Geometry.md) measures **after** correction, checks all grains including sleepers and counts each overlapping pair once. These populations and denominators differ. The table uses the first straight run with transport. Relative depth is overlap divided by the sum of the two radii.

| Phase | Overlapping pairs | 95th percentile, µm | Over 9% | Over 50% |
|---|---:|---:|---:|---:|
| Initial packing | 3,883,990 | 18.22 | 54 | 0 |
| End of dig | 4,697,457 | 496.51 | 647,407 | 63,437 |
| Lift | 4,077,965 | 102.12 | 86,155 | 484 |
| Release | 4,057,157 | 96.36 | 67,758 | 0 |
| After one second | 4,049,450 | 97.37 | 67,212 | 0 |

At the end of the dig, those 63,437 severe pairs involved 32,020 distinct grains. Four pairs had coincident centres. Only 6.8% of all overlapping pairs had their midpoints within 3 mm of the scoop's back wall, yet 59.0% of severe pairs were in that region. Within 10 mm the share reached **93.9%**. The baseline solver also had 65,633 severe pairs, 94.5% within 10 mm. Proximity identifies a place to investigate. It cannot by itself identify the cause.

[Geometry for all variants](results/geometry.csv) · [Back wall distances](results/dig.csv) · [Actual plane intersections](Slices.cjs)

## Independent small-step test

The [80-grain CPU study](Reference.md) compares genome 947 and an analytical spring under changing floor shear over three independent packings. All six runs still exceeded 1 rad/s RMS spin in the final 10 ms of a 300 ms simulation. All three learned runs were below 1 mm/s translational RMS by then. The moving floor supplied more work to each learned bed. Results at [100 ms](results/ref100/summary.csv) and [300 ms](results/ref300/summary.csv) are numerical references only. No physical litter calibration was performed.

## Reproduce

Run in the Sift project root with Windows x64, LLVM-MinGW, Node 18+ and a hardware D3D11 device. The full run creates about 452 MiB of raw diagnostic snapshots under a fresh Checks directory. The committed report includes only the compact plane data and measurements. The second command is a shorter independent check.

```powershell
./Approaches/04-EXAMM-2/Dense3D/Run.ps1 -Compiler clang++.exe
./Approaches/04-EXAMM-2/Dense3D/Run.ps1 -Compiler clang++.exe -Repeats 1 -Paths 1
```

[Run.ps1](Run.ps1) builds the four native tools, executes the studies, validates the tables and generates a standalone HTML comparison. To recheck the archived data without a GPU, run these commands from this directory.

```powershell
node Check.cjs results
node Report.cjs results
```

The full trial file SHA-256 is `70591b5adca949a01839dfbf19d5f99c223461ce03569a3924c8b7615e842637`. Atomic list order and floating-point accumulation can change individual GPU trajectories between repeats. The hash identifies this recording only.

**Next test.** Interpolate the moving scoop through smaller local steps. Alternate tool and grain corrections around the back wall. Compare severe pairs, pickup, net displacement after release and GPU cost across all paths and additional packings before changing the baseline solver.
