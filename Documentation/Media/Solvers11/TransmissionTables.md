# Paired response at 100 ms

All displacements are in mm. Each slat setting uses the same IDs across all five solvers.
The two contrasts compare a pulse to the hold. Mean and median use half the difference
between opposite pulses. The final column requires both contrasts to exceed 0.05 mm.
See the [protocol](README.md) for clearance and selection limits.

| Slats | Solver | IDs | P − H | H − N | Mean | Median | Both >0.05 mm |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 7,161 | 0.02426 | 0.01419 | 0.01922 | 0.00756 | 12.54% |
| 12 | Compact TRACE | 7,161 | 0.05441 | 0.04380 | 0.04910 | 0.00000 | 0.14% |
| 12 | EXAMM - 9 | 7,161 | 0.00625 | 0.00727 | 0.00676 | 0.00000 | 0.01% |
| 12 | EXAMM - 10 | 7,161 | 0.03496 | 0.03349 | 0.03422 | 0.00000 | 0.00% |
| 12 | EXAMM - 11 | 7,161 | 0.04161 | 0.04333 | 0.04247 | 0.00000 | 0.10% |
| 21 | Grain GPU | 10,309 | 0.01905 | 0.02313 | 0.02109 | 0.00739 | 3.58% |
| 21 | Compact TRACE | 10,309 | 0.12333 | 0.11004 | 0.11669 | 0.00000 | 1.78% |
| 21 | EXAMM - 9 | 10,309 | 0.01948 | 0.01927 | 0.01938 | 0.00000 | 0.32% |
| 21 | EXAMM - 10 | 10,309 | 0.07999 | 0.09635 | 0.08817 | 0.00000 | 0.25% |
| 21 | EXAMM - 11 | 10,309 | 0.08155 | 0.09277 | 0.08716 | 0.00000 | 0.49% |

## Sensitivity to initial depth and screening

Every entry is a mean signed response at 100 ms. The full-duration screen also
requires clearance through 200 ms. Empty groups are omitted.

| Slats | Group | IDs | Grain GPU | Compact TRACE | EXAMM - 9 | EXAMM - 10 | EXAMM - 11 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | Before screening | 16,637 | 0.33883 | 0.18611 | 0.13367 | 0.85756 | 0.90575 |
| 12 | Shared across both slat counts | 7,064 | 0.01912 | 0.04970 | 0.00673 | 0.03439 | 0.04241 |
| 12 | Clear through 200 ms | 1,691 | -0.00022 | 0.00267 | 0.00026 | 0.00381 | 0.00250 |
| 12 | Height below 11 mm | 354 | 0.02364 | 0.01934 | 0.00323 | 0.01961 | 0.04638 |
| 12 | Height at least 14 mm | 4,523 | 0.02585 | 0.05368 | 0.00695 | 0.04088 | 0.04416 |
| 12 | 4–7 initial hops | 1,808 | 0.00547 | 0.03255 | 0.00514 | 0.01392 | 0.02401 |
| 12 | At least 8 initial hops | 5,322 | 0.02417 | 0.05496 | 0.00731 | 0.04108 | 0.04890 |
| 12 | Within 12 mm of centre | 2,538 | -0.00254 | 0.00070 | 0.00009 | 0.00000 | -0.00008 |
| 21 | Before screening | 16,637 | 0.07477 | 0.21493 | 0.17677 | 0.57840 | 0.57647 |
| 21 | Shared across both slat counts | 7,064 | 0.01532 | 0.09223 | 0.01129 | 0.08934 | 0.08369 |
| 21 | Clear through 200 ms | 9,573 | 0.01953 | 0.11303 | 0.01849 | 0.08612 | 0.08086 |
| 21 | Height below 11 mm | 1,034 | 0.03437 | 0.16655 | 0.03502 | 0.05552 | 0.05685 |
| 21 | Height at least 14 mm | 5,176 | 0.01502 | 0.08990 | 0.01219 | 0.12172 | 0.11264 |
| 21 | 4–7 initial hops | 3,992 | 0.02601 | 0.13459 | 0.02487 | 0.04497 | 0.05260 |
| 21 | At least 8 initial hops | 6,282 | 0.01807 | 0.10568 | 0.01591 | 0.11571 | 0.10907 |
| 21 | Within 12 mm of centre | 3,550 | 0.00552 | 0.00243 | 0.00070 | 0.00042 | 0.00228 |
