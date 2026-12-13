# Paired response at 100 ms

All displacements are in mm. Each slat setting uses the same IDs across all four solvers.
The two contrasts compare a pulse to the hold. Mean and median use half the difference
between opposite pulses. The final column requires both contrasts to exceed 0.05 mm.
See the [protocol](Transmission.md) for clearance and selection limits.

| Slats | Solver | IDs | P − H | H − N | Mean | Median | Both >0.05 mm |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 7,271 | 0.02320 | 0.01409 | 0.01864 | 0.00801 | 12.36% |
| 12 | Compact TRACE | 7,271 | 0.05613 | 0.04364 | 0.04988 | 0.00000 | 0.23% |
| 12 | EXAMM - 9 | 7,271 | 0.00691 | 0.00695 | 0.00693 | 0.00000 | 0.01% |
| 12 | EXAMM - 10 | 7,271 | 0.03874 | 0.03274 | 0.03574 | 0.00000 | 0.00% |
| 21 | Grain GPU | 10,416 | 0.01963 | 0.02335 | 0.02149 | 0.00751 | 3.70% |
| 21 | Compact TRACE | 10,416 | 0.12683 | 0.11033 | 0.11858 | 0.00000 | 1.94% |
| 21 | EXAMM - 9 | 10,416 | 0.02014 | 0.01927 | 0.01971 | 0.00000 | 0.35% |
| 21 | EXAMM - 10 | 10,416 | 0.08140 | 0.09247 | 0.08693 | 0.00000 | 0.33% |

## Sensitivity to initial depth and screening

Every entry is a mean signed response at 100 ms. The full-duration screen also
requires clearance through 200 ms. Empty groups are omitted.

| Slats | Group | IDs | Grain GPU | Compact TRACE | EXAMM - 9 | EXAMM - 10 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 12 | Before screening | 16,637 | 0.33874 | 0.18536 | 0.13369 | 0.86230 |
| 12 | Shared across both slat counts | 7,148 | 0.01878 | 0.05059 | 0.00694 | 0.03607 |
| 12 | Clear through 200 ms | 2,164 | 0.00072 | 0.00637 | 0.00082 | 0.00924 |
| 12 | Height below 11 mm | 433 | 0.01448 | 0.02512 | 0.00463 | 0.02299 |
| 12 | Height at least 14 mm | 4,524 | 0.02610 | 0.05330 | 0.00695 | 0.04136 |
| 12 | 4–7 initial hops | 1,910 | 0.00491 | 0.03771 | 0.00605 | 0.01976 |
| 12 | At least 8 initial hops | 5,330 | 0.02383 | 0.05452 | 0.00724 | 0.04159 |
| 12 | Within 12 mm of centre | 2,574 | -0.00302 | 0.00070 | 0.00013 | 0.00000 |
| 21 | Before screening | 16,637 | 0.07476 | 0.21565 | 0.17676 | 0.57668 |
| 21 | Shared across both slat counts | 7,148 | 0.01550 | 0.09481 | 0.01151 | 0.08772 |
| 21 | Clear through 200 ms | 9,912 | 0.01933 | 0.11211 | 0.01838 | 0.08206 |
| 21 | Height below 11 mm | 1,114 | 0.03516 | 0.16584 | 0.03536 | 0.06704 |
| 21 | Height at least 14 mm | 5,176 | 0.01501 | 0.09152 | 0.01214 | 0.11901 |
| 21 | 4–7 initial hops | 4,088 | 0.02667 | 0.13519 | 0.02536 | 0.04842 |
| 21 | At least 8 initial hops | 6,293 | 0.01824 | 0.10815 | 0.01606 | 0.11202 |
| 21 | Within 12 mm of centre | 3,583 | 0.00565 | 0.00140 | 0.00075 | 0.00001 |
