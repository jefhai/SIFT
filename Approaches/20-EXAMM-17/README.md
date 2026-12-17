# EXAMM‑17 · Sustained granular contacts

> **Active model · CPU EXAMM.** [Genome 232](Train/Native/winner.json) has 18 hidden nodes, 346 active parameters and one recurrent value per contact. [The current cell](Train/Native/Cell.hlsl) was evolved and fitted with native EXACT. See the [training report](../NativeContacts/README.md), [contact audit](Train/Native/audit.json) and [current physical checks](Train/Native/Results/stability.txt).
>
> **Experimental limitation.** The model passed 21 of 22 development limits. Bare-floor discharge height error was 25.37% against a 20% limit. This is a known regression. The earlier fitting scripts, results and weights outside `Train/Native` are historical.

In **Auger** (F12 in SIFT), switch between EXAMM‑17 and EXAMM‑16. The [controls](../../Documentation/Auger.md) include a rubber mat and separate material settings for grain pairs, basin, pipe, blade and shaft, floor and mat.

**Experimental status.** These are development measurements from one GPU. We used the fixtures to tune the numerical solver. They cannot establish generalization or commercial accuracy. The comparator is a separate soft-sphere DEM simulation with assumed material properties. No physical litter or surface samples have been calibrated.

## What is learned

Each retained contact uses the same recurrent cell. It receives static and sliding friction, rolling resistance, restitution, stiffness normalized by reduced mass and timestep, approach, tangential slip, rolling speed, previous normal impulse, signed gap, a solid boundary indicator and a recurrent value. There is no auger ID or surface name in the cell. Four rescaled tanh outputs set the stick-to-slide interpolation, rolling mobilization, rebound and normal recovery. One hidden activation is carried to the next contact step.

The [GPU kernel](../../Assets/Resources/Auger17.compute) handles neighbour discovery, geometry, gravity and integration. It evaluates the learned law, projects impulses onto friction and rolling limits and performs eight simultaneous Jacobi passes at 1,200 steps/s. The direction and magnitude of prior shear and rolling impulses persist by contact ID. A sticking contact can carry shear at zero slip. A normal rebound is allowed on new impacts above 0.065 m/s. The endpoints 0 and 1 override the network rebound prediction there. The solver also applies penetration recovery, corrects penetration of rigid boundaries and limits translation and rotational surface speed to 4 m/s. These are explicit numerical choices. The model is a hybrid.

**Scan order belongs to GPU neighbour discovery.** The old fixed scan direction could favour one side of the bed when a grain had more neighbours than free slots. We now vary traversal independently across the three axes using a stable hash of grain ID. Pair candidates use a symmetric 0.4 mm look-ahead. Matching previous contacts survive changes in encounter order. Each grain has 24 slots, including at most one nearest solid. Two 32-byte record arrays use 230.4 MB total at 300,000 grains. Keys, linear impulses, rebound targets and mass weighting retain full precision. Stored rolling impulses, recurrent value and friction limits use half precision. The traversal still has a cap and GPU atomics can change encounter order. The tests log dropped directed contacts, including transient overflows at the sampled times.

## Historical results

[GPU snapshots and scores](Results/gpu.csv) and [DEM scores](Reference/dem.csv) use the [same metrics](Reference/metrics.py). R90 is the radius containing 90% of the grain centres about a fixed origin. Top 99th is the 99th percentile of grain top elevations. Both are in mm. The angle is a fitted slope of the central surface. A flat or very scattered distribution can have no meaningful fit.

| Case | Solver | R90 | Top 99th | Above first layer | Slope |
| --- | --- | ---: | ---: | ---: | ---: |
| Prepared cone, bare, 4 s | EXAMM‑16 | 245.62 | 2.46 | 0 | unresolved |
| | EXAMM‑17 | 43.53 | 19.98 | 5,846 | 22.11° |
| | DEM 24 kHz | 43.46 | 19.94 | 5,846 | 22.05° |
| Prepared cone, mat, 4 s | EXAMM‑17 | 43.48 | 19.99 | 5,846 | 22.12° |
| | DEM 24 kHz | 43.46 | 19.89 | 5,846 | 22.03° |
| Discharge, bare, 3 s | EXAMM‑16 | 335.21 | 3.26 | 0 | unresolved |
| | EXAMM‑17 | 318.49 | 5.66 | 546 | unresolved |
| | DEM 24 kHz | 299.48 | 5.45 | 494 | unresolved |
| Discharge, mat, 3 s | EXAMM‑17 | 67.18 | 12.62 | 2,750 | 9.75° |
| | DEM 24 kHz | 77.74 | 11.02 | 2,346 | 7.90° |

The prepared 7,557-grain cone starts near 22.22°. This is a support test. It does not measure the maximum angle of repose. At ten seconds EXAMM‑17 retained 22.08° on the floor and 22.10° on the mat, with 0.012 and 0.007 mm RMS motion in the last second.

The discharge replays the **same 5,043 incoming grains** in the same batches for every solver. Time is measured after the last injection interval. We substitute the mat material over the entire reference plane for the mat benchmark. The interactive mat has finite edges and sits 4 mm higher. EXAMM‑16 retains its global defaults and lacks a separate mat. The comparison includes changes to the numerical solver and materials as well as the network. On rubber, the EXAMM‑17 mound is about 14% too narrow and 14% too high relative to this DEM. The bare discharge was still moving at 3 s. By 10 s, last-second RMS motion was 0.013 mm bare and 0.009 mm on rubber.

[Single-grain probes](Results/impact.csv) use 100 mm drops. Requested restitution of 0.45 on the floor yielded 0.447 by velocity ratio. A 0.05 target on rubber gave 0.078. Requests of 0 and 1 produced the endpoints. From a 0.16 m/s launch, a sliding grain travelled 37.57 mm on bare flooring versus 11.78 mm on rubber. Changing an inactive profile left the sampled drop traces identical. Predictive wall contact can start about 0.98 mm above the surface, so absolute bounce height alone overstates rebound for small coefficients.

[Full basin tests](Results/bed.csv) recorded 112 snapshots. At zero RPM no grains escaped in 4 s at 120,000 grains or 2 s at 300,000. At 150 RPM and 120,000 grains, 535 were near the mat at 4 s. No directed contacts were dropped in any recorded snapshot. Unsampled substeps may differ. The separate Unity check follows individual IDs through the pipe lip, checks landings, refills, profile edits, mat changes and switching back to EXAMM‑16.

[All 22 regression checks](Results/checks.txt) passed this run. [check.py](check.py) specifies development tolerances. The [independent reference](Reference/README.md) includes timestep and stiffness sensitivity. Its soft mat permitted penetration deeper than a grain radius during a fast impact. Results depend on these material assumptions. Repeated runs, measured materials, other grain mixes and much longer resting tests are needed before treating these figures as predictive.

## Historical training and reproduction

[Train/fit.py](Train/fit.py) runs a small local neuroevolution experiment in PyTorch. Six candidates search width and recurrent wiring with inherited weights, 650 gradient updates each. Selection uses weighted response error plus a width penalty. The selected cell has 12 hidden units and feeds back unit 10 (zero based). This run did not invoke the upstream EXACT executable. It optimizes contact targets, without full-trajectory backpropagation or an end-to-end speed objective.

- [Synthetic fixtures](Data/Synthetic) define 9,600 windows using seed 170712. Each has 16 steps. The held-out selection and audit seeds are 170713 and 170714, with 1,600 and 2,000 windows.
- [Dense fixtures](Data/Bulk) supply 4,641 additional training windows from four 48 kHz simulations sampled at 1,200 Hz. They contain 3,384 pair and 1,257 wall windows. The reduced-mass teacher in the training script uses the loads and kinematics to generate response labels. The dense simulations supply inputs to a supervised contact task.
- [Selection scores](Results/selection.csv) and the [synthetic audit](Results/audit.json) are separate. Audit RMSE was 0.231 for sliding probability against binary labels, 0.052 for rolling mobilization, 0.031 for rebound and 0.011 for recovery. These are dimensionless response errors. The trained [weights](Train/weights.json) and [shader cell](Train/Cell.hlsl) are included.

From this folder, Python with NumPy and CPU PyTorch can regenerate the training data and weights. Retraining overwrites the selection, audit, weights and shader cell.

~~~powershell
python Data/bulk.py "$env:TEMP/bulk17.npz"
python Train/fit.py --bulk "$env:TEMP/bulk17.npz"
~~~

Run the following from the root of the main checkout. The matching static site is on the gh-pages branch. Use a separate checkout at the revision below for the published measurements. Node probes use Playwright, hardware WebGPU in Edge and Python with NumPy. Set SIFT_WEB to the site root when using an existing checkout. The generator writes the HLSL include and browser kernel. The probes overwrite the corresponding local result CSVs. The final command also works independently on the archived results.

~~~powershell
git clone --single-branch --branch gh-pages https://github.com/jefhai/SIFT.git ../SiftWeb/public
git -C ../SiftWeb/public checkout --detach a6928f5aac7216d60e520f7810bc057608a77bde
$env:SIFT_WEB = (Resolve-Path ../SiftWeb/public).Path
python Tools/WebGPU/auger17.py
node Tools/WebGPU/impacts17.cjs
node Tools/WebGPU/bed17.cjs
node Tools/WebGPU/bench17.cjs
python Approaches/20-EXAMM-17/check.py
~~~

Use the [reference instructions](Reference/README.md) to regenerate the DEM scores independently. The original fixture inputs are included. The archived WebGPU results identify the browser and shader hashes in the Results directory.
