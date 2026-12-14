# EXAMM‑13 on the full bed

**EXAMM‑13 missed the 30% mean GPU time reduction target against compact TRACE.** The six-run means were 18.53 ms and 25.50 ms per frame. The target was at most 17.85 ms.

![GPU timings and severe overlap counts](Comparison.svg)

[All models](means.csv) · [Individual runs](runs.csv) · [Matched comparisons](paired.csv) · [Timing estimates](estimates.csv)

## EXAMM‑13 relative to local TRACE

| Metric | TRACE ms | EXAMM‑13 ms | Reduction | 30% target ms | Goal | Runs meeting goal | Saved ms, approximate 95% interval |
|---|---:|---:|---:|---:|:---:|---:|---:|
| Whole stroke | 25.499 | 18.534 | 27.31% | 17.849 | Missed | 0/6 | 6.965 [6.742, 7.188] |
| P95 frame | 36.960 | 32.419 | 12.29% | 25.872 | Missed | 0/6 | 4.541 [4.087, 4.995] |
| Sweep | 33.538 | 28.874 | 13.91% | 23.476 | Missed | 0/6 | 4.663 [4.382, 4.945] |
| Lift | 32.479 | 29.093 | 10.42% | 22.735 | Missed | 0/6 | 3.385 [3.113, 3.658] |

Each run uses the same 184-frame stroke. The sweep covers frames 43–74 and the lift covers 75–100. P95 is the mean of the six within-run 175th sorted frame times. Reductions use the ratio of the run means. A negative reduction indicates more GPU time. Goals use unrounded values.

Saved milliseconds are TRACE minus EXAMM‑13 within each repeat. Each adjacent pair of repeats reverses the solver order. The interval uses Student’s t with two degrees of freedom on the three resulting block means. It assumes independent, approximately normal block means. With three blocks on one machine this is a rough indication of timing variation. The goal check uses the point estimate alone.

## Matched cohort

| Solver | Mean ms | P95 ms | Sweep ms | Lift ms | F074 severe | F101 severe | F184 severe |
|---|---:|---:|---:|---:|---:|---:|---:|
| Grain GPU | 12.449 | 27.255 | 15.140 | 25.616 | 137,674.83 | 54,929.17 | 5 |
| Compact TRACE | 25.499 | 36.960 | 33.538 | 32.479 | 0 | 0 | 0 |
| EXAMM-12 | 15.955 | 29.340 | 26.131 | 24.319 | 86.33 | 0.5 | 0.5 |
| EXAMM-13 | 18.534 | 32.419 | 28.874 | 29.093 | 0 | 0 | 0 |

A severe pair has a centre distance below half the sum of its two radii. Counts average all pairs in the full bed at the end of the sweep, the first hold frame after lifting and the end of the stroke. A zero at these checkpoints can miss a transient overlap. This measure differs from the share of carried mass with overlap above 10%.

## Scope

The four paired models share one device, 1,850,398 grains and one 12-slat development trajectory. The other eleven rows use three repeats from the earlier Solvers12 session and are excluded from paired comparisons. GPU timestamps exclude rendering and do not measure input latency. SIFT uses a compact local TRACE adaptation. These figures cannot be attributed to the authors’ released model. Neither the speed measurements nor these geometry checks validate accuracy against real material.
