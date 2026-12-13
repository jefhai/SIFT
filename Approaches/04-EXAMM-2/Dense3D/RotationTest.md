# Contact rotation and memory identity on the GPU

Run from this folder on x64 Windows with LLVM-MinGW and a hardware Direct3D 11 device. The test compiles the HLSL at runtime using FXC, shader model 5 and optimization level 3. It requires the [frozen CPU genome](../../03-EXAMM/ContactLab/resting/results/slope-5167/Model.h) and the shader sources in their original relative locations.

```powershell
$exe = Join-Path $env:TEMP RotationTest.exe
clang++.exe -std=c++17 -O3 -Wall -Wextra -static RotationTest.cpp -ld3d11 -ld3dcompiler_47 -o $exe
if ($LASTEXITCODE) { throw "Compilation failed" }
& $exe
if ($LASTEXITCODE) { throw "GPU test failed" }
```

Use `& $exe --cache-only` to isolate the page and recurrent memory test. Both modes passed on an NVIDIA GeForce RTX 5070 Ti. A second full run returned the same printed values.

## Which history belongs to a moving pair?

The test shader includes [Contacts.hlsl](../Contacts.hlsl) without defining `SIFT_DENSE3D`. This directly executes the shared production `findState` and [evaluate947](../Genome.hlsl) functions. Thirty-two owners run for 96 dispatches each. An owner sees between zero and 17 neighbours, with the same keys reused across different owners. The order is shuffled with MT19937 seed 347715. Several intervals shrink a list, remove every pair or restore prior keys. Unused slots start with plausible stale keys and remain dirty after the list shrinks.

The synthetic allocator uses two alternating banks of disjoint, non-contiguous four-lane blocks. Each block has four key and state rows and four payload rows. The first payload's last word links to the older block. The harness stores consecutive contact age in the first payload word. The CPU separately maintains one double-precision network per owner and neighbour, resets it when the pair was absent on the last tick, and computes expected addresses from prior slot positions. It checks the address and age exactly and both raw network outputs to an absolute tolerance of 0.00002.

| Measurement | Observed |
|---|---:|
| Visits | 37,056 |
| Retained from preceding tick | 29,397 |
| Retained but moved to another slot | 27,379 |
| Found after traversing two or more links | 18,321 |
| Returned after separation | 7,115 |
| Address or age mismatches | 0 |
| Maximum absolute raw stiffness output error | 3.7493 × 10⁻⁷ |
| Maximum absolute raw shear output error | 5.1669 × 10⁻⁷ |

The replay isolates list traversal, recurrent state and rebirth. The allocator, contact schedule and inputs are synthetic. It does not measure atomic allocation pressure, memory exhaustion, broad-phase ordering, real spring storage or complete solver stability.

## Rotating the spring

The second kernel includes [Rotation.hlsl](Rotation.hlsl). It tests 8,594 single changes of normal and 32 curved paths of 512 steps each, with unit and micrometre-scale springs. It checks positive and negative quarter turns, the Z → X → Y → Z spherical triangle, zero spring, coincident and near-coincident normals, axis poles, octahedral seams and reversals. Random directions use MT19937 seed 521831. All input normals are unit directions to floating-point precision.

The CPU uses double precision and carries components in the great-circle tangent bases. The component perpendicular to the path stays fixed. The component along the path follows its new tangent. The CPU then applies the requested twist around the new normal. The GPU also runs a second history in which each previous normal is packed and unpacked using two 16-bit octahedral coordinates. A reverse traversal negates every twist in reverse order.

Spring errors below are Euclidean vector differences divided by the original spring length. Tangency measures absolute normal projection divided by that length. Zero springs must stay zero. The path metrics compare endpoints, so they do not bound every intermediate vector. Values are maxima rounded upward.

| Measurement | Observed | Limit |
|---|---:|---:|
| Single turn outside the reversal guard | 2.759 × 10⁻⁶ | 2 × 10⁻⁵ |
| Curved path | 4.207 × 10⁻⁵ | 10⁻⁴ |
| Reverse traversal outside the guard | 1.850 × 10⁻⁵ | 2 × 10⁻⁴ |
| Tangency including packed histories | 1.127 × 10⁻⁷ | 2 × 10⁻⁶ |
| Relative length drift including packed histories | 9.168 × 10⁻⁶ | 10⁻⁴ |
| Packed normal chord error | 6.232 × 10⁻⁵ | 7 × 10⁻⁵ |
| Decoded normal unit-length error | 1.392 × 10⁻⁷ | 10⁻⁶ |
| Packed spring, ordinary turns and curves | 0.001560 | 0.004 |
| Packed spring, 128 turns about 14.3 mrad short of π | 0.006570 | 0.01 |

## Reversal limitation

An exact half-turn has no unique shortest rotation axis. The helper uses the incoming spring as the fallback axis, leaves that spring unchanged, and then applies the twist. The regression calls the helper deliberately even when the production solver would discard the history.

Across 262 exact or near reversals, the maximum forward error against the specified fallback and full-precision reference was 0.001801, below the diagnostic limit of 0.01. **The reverse traversal reached a relative error of 2.0**, a fully reversed spring. With a quarter-turn twist at an exact reversal, the return trip selects a different axis because its incoming spring has changed. The maximum packed forward error was **1.999956**. Quantization can change the rotation axis dramatically when the two normals nearly cancel. These two large direction errors are reported explicitly, outside the ordinary direction tolerances.

In spin and transport mode, [the solver](../Contacts.hlsl) rejects reuse when the unpacked previous normal dotted with the new normal is at most −0.9999. It discards both the prior elastic spring and the recurrent hidden state before processing that contact. This sacrifices stored shear on extreme turns. The GPU's packed dot products placed all 262 singular test cases inside that guard and the 128 neighbouring probes outside it. The test verifies classification and the standalone helper. It does not dispatch the full solver's rejection branch.
