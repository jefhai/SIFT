# Two learned edge passes

[Edges.py](../Train/Edges.py) fits scalar pair and surface messages from the 400 Hz references. For each edge type, three learned centres and three positive gains define a piecewise-linear function of distance divided by the sum of radii or by one radius. One positive scalar attenuates the summed pair message as its total weight increases. Each layer uses the same 13 numbers. Geometry and neighbours are recomputed between the two passes.

## Comparison and ablation

The first Hybrid run fitted one shared set. Its largest pair hinge fell to 0.374 times the sum of radii. It therefore emitted no pair message over most of the overlap range encountered by discrete grains. The [shared export](edge-shared.json) and its [training trace](edge-fit.csv) remain available. Hybrid now routes by the known length convention at export. One expert handles 1 mm per encoded unit on litter. The second handles 3.6 and 6.8 mm per encoded unit on the two Sand datasets. The two sets occupy 26 learned scalars and evaluate 13 for each run. This is a change in parameter capacity. No extra training examples or update steps were added.

| Frozen model | DEM mean error | Sand mean error | Largest pair hinge |
| --- | ---: | ---: | ---: |
| Extrapolated input | 0.11372 | 0.06986 | — |
| DEM only | 0.08678 | 0.25067 | 1.011 |
| MPM only | 0.10148 | 0.07377 | 0.350 |
| Hybrid shared | 0.10147 | 0.07390 | 0.374 |
| Hybrid conditional | 0.08681 | 0.07386 | 1.009 on DEM and 0.373 on Sand |

These are mean Euclidean errors **in the encoded units of each domain** over perturbed validation patches. For DEM one unit equals one millimetre. Sand values pool two length scales, so comparisons belong within a column. The [single-set validation](edge-validation.csv) and [conditional validation](edge-conditioned-validation.csv) use the same held patches. The dense Sand samples permit close material points. A rigid support objective conflicts with some native wall clearances. None of the fits improved the mean Sand patch error over the perturbed extrapolation. The isolated edge test gives no ranking of complete solvers.

## Training design

- Each run uses 320 Adam updates of four patches with 72 target IDs per patch. Hybrid receives two DEM and two MPM patches per update. The two [conditional experts](edge-conditioned-fit.csv) train on the same schedule and corruption samples as the shared Hybrid. Validation uses 128 patches per domain.
- DEM patches contain 144 grains. Sand patches use 96 nearby material points, with loss on the central 72 to reduce crop-edge effects. A fixed sampler reads only the [indexed records](../MPM/index.csv) assigned to each partition. Training never uses held-out records. Sand training is balanced between 2D and 3D.
- The input extrapolates one measured past displacement and adds randomized perturbations with standard deviation up to 0.09 encoded units. The loss compares positions and local spacing to measured next-frame targets. The pair term penalizes excess compression relative to the clean reference and preserves native MPM overlap. Surface training additionally samples corrupted rigid support distances against a 1.005-radius clearance target. This is a common synthetic augmentation for all arms. The shader receives the trained gains and centres.
- [Frozen support checks](edge-support.csv) evaluate 10,001 floor distances and 16,641 orthogonal corner combinations from −4 to 1 radii. Each isolated two-pass response finished between 1.0049 and 1.0057 radii on the tested axes. These probes exclude neighbouring grains, moving geometry and motion gating. They cannot guarantee containment in closed-loop simulation.

## Reproduce

Generate the [DEM cases](../Data/README.md) and place the two indexed training TFRecord slices in the MPM work directory. Use Python with CPU PyTorch and NumPy from the project root. The first command fits all comparison arms and then the conditional Hybrid. The second rechecks existing coefficients only.

```powershell
$src = 'Approaches/13-EXAMM-10/Train'
python -B "$src/Edges.py" Checks/Examm10
python -B "$src/Edges.py" Checks/Examm10 --verify-only
```
