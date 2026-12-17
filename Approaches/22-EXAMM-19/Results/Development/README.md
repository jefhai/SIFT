# EXAMM‑19 development log

## Solver trials

[Windows pilot frames](windows-pilots.csv) retain both 40-frame blocks for every implementation trial. Each row timed an earlier weight export. All use the same grain counts, distribution, RPM, tick rate and six simultaneous impulse passes. The frozen, refined weights have [their own measurements](../windows.csv), which determine the main result.

| Variant | Change tested |
|---|---|
| Paired | Split contact enumeration from recurrent inference. Private D3D scratch alone gave little Windows gain. |
| Shared | Switch D3D to per-lane columns in shared memory. Carry the centre and radius through relaxation. Remove the forced restitution endpoints. |
| Flat | Test a flattened spatial traversal. The browser became slower, so this traversal was discarded. |
| Sort | Use the Shared variant with a stable Morton permutation of the auger charge. |
| Linear | Place low and high contact slots in separate banks. Fetch neighbour velocity during the candidate test only when the gap exceeds the minimum search allowance. Accepted contacts always read the complete motion for inference. |
| Tight | Keep only velocity, spin and associated counts in the Windows auger state. Read geometry from the positions buffer. |
| Grid235 | Use 235 cells per metre with the same physical contact reach. Verify every starting centre and radius by reading the GPU buffers. |
| Final | Repeat the Grid235 implementation with the first-stage weights. This label is from the staging directory before the endpoint assertion required another CPU refit. |

The earlier Grid235 and Final trials gave approximately 82.6 and 83.1 FPS at 120,000 grains, then 21.6 and 21.3 FPS at 300,000. The old model remained available throughout. These pilots informed the implementation, so their timings are excluded from the scored comparison.

## Why the final model changed

A direct assertion in the pre-existing impact fixture checks the requested restitution endpoints at absolute error below 0.00001. The first network missed this after the hard-coded endpoint assignments were removed. The test and tolerance were kept.

The [first conditioning sweep](initial-bounds.csv) kept both restitution scales unchanged, added either 3,200 or 9,000 endpoint histories and tested target margins of 1.8%, 3.5%, 6% and 8.5%. It reached both endpoints on the validation set but raised the intermediate restitution error. The [second sweep](../../Train/bounds.csv) halved both training scales for restitution and used smaller margins. This reduced distortion from the tanh activations. The second winner meets the endpoint requirement through the same learned output used at intermediate settings.

The synthetic histories, the separate DEM reference and the rendered performance tests address different questions. Material coefficients and the DEM teacher have not been calibrated to a particular physical litter. The two timings per rendered configuration are too few for a confidence interval or a hardware-independent speed claim.
