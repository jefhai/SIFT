# Paired response at 100 ms

All displacements are in mm. Each slat setting uses the same IDs across all five solvers.
The two contrasts compare a pulse to the hold. Mean and median use half the difference
between opposite pulses. The final column requires both contrasts to exceed 0.05 mm.
See the [protocol](README.md) for clearance and selection limits.

| Slats | Solver | IDs | P − H | H − N | Mean | Median | Both >0.05 mm |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 6,861 | 0.02533 | 0.01459 | 0.01996 | 0.00799 | 12.42% |
| 12 | Compact TRACE | 6,861 | 0.05429 | 0.04068 | 0.04749 | 0.00000 | 0.10% |
| 12 | EXAMM - 10 | 6,861 | 0.03587 | 0.03256 | 0.03421 | 0.00000 | 0.00% |
| 12 | EXAMM - 11 | 6,861 | 0.04014 | 0.03885 | 0.03949 | 0.00000 | 0.03% |
| 12 | EXAMM - 12 | 6,861 | 0.21505 | 0.18698 | 0.20102 | 0.00000 | 3.37% |
| 21 | Grain GPU | 9,980 | 0.01909 | 0.02260 | 0.02084 | 0.00719 | 3.45% |
| 21 | Compact TRACE | 9,980 | 0.12608 | 0.11204 | 0.11906 | 0.00000 | 1.67% |
| 21 | EXAMM - 10 | 9,980 | 0.07976 | 0.09655 | 0.08815 | 0.00000 | 0.29% |
| 21 | EXAMM - 11 | 9,980 | 0.08066 | 0.08974 | 0.08520 | 0.00000 | 0.38% |
| 21 | EXAMM - 12 | 9,980 | 0.33243 | 0.35408 | 0.34325 | 0.06271 | 18.07% |

## Sensitivity to initial depth and screening

Every entry is a mean signed response at 100 ms. The full-duration screen also
requires clearance through 200 ms. Empty groups are omitted.

| Slats | Group | IDs | Grain GPU | Compact TRACE | EXAMM - 10 | EXAMM - 11 | EXAMM - 12 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | Before screening | 16,637 | 0.33871 | 0.18425 | 0.85888 | 0.90435 | 1.27896 |
| 12 | Shared across both slat counts | 6,780 | 0.02021 | 0.04807 | 0.03457 | 0.03966 | 0.19888 |
| 12 | Clear through 200 ms | 1,098 | -0.00349 | 0.00498 | 0.00888 | 0.00698 | 0.02196 |
| 12 | Height below 11 mm | 171 | 0.02904 | 0.00342 | 0.01451 | 0.03058 | 0.66419 |
| 12 | Height at least 14 mm | 4,528 | 0.02607 | 0.05071 | 0.04117 | 0.04381 | 0.18548 |
| 12 | 4–7 initial hops | 1,549 | 0.00440 | 0.03150 | 0.01107 | 0.01903 | 0.22470 |
| 12 | At least 8 initial hops | 5,281 | 0.02480 | 0.05240 | 0.04106 | 0.04566 | 0.19445 |
| 12 | Within 12 mm of centre | 2,410 | -0.00223 | 0.00005 | 0.00000 | -0.00030 | 0.03226 |
| 21 | Before screening | 16,637 | 0.07477 | 0.21563 | 0.57362 | 0.57970 | 0.91312 |
| 21 | Shared across both slat counts | 6,780 | 0.01516 | 0.09540 | 0.09271 | 0.08360 | 0.29179 |
| 21 | Clear through 200 ms | 8,716 | 0.01948 | 0.11924 | 0.09193 | 0.08553 | 0.30829 |
| 21 | Height below 11 mm | 911 | 0.03477 | 0.16845 | 0.05729 | 0.06339 | 0.48487 |
| 21 | Height at least 14 mm | 5,176 | 0.01498 | 0.09202 | 0.12262 | 0.11010 | 0.30907 |
| 21 | 4–7 initial hops | 3,709 | 0.02615 | 0.13854 | 0.04307 | 0.05124 | 0.35970 |
| 21 | At least 8 initial hops | 6,237 | 0.01778 | 0.10787 | 0.11513 | 0.10555 | 0.33383 |
| 21 | Within 12 mm of centre | 3,439 | 0.00535 | 0.00167 | -0.00013 | 0.00200 | 0.06621 |
