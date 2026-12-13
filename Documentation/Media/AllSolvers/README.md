# Eleven GPU solvers on the same scoop stroke

![Time, elevated grains, overlapping pairs and tray intrusions](Comparison.svg)

[Means](means.csv) · [Individual runs](runs.csv) · [GPU times](frames.csv) · [Order and p95](summary.csv) · [Snapshot measurements](quality.csv) · [Raw clocks](host.csv)

On the NVIDIA GeForce RTX 5070 Ti, EXAMM - 9 used **39.25% less GPU
time per frame** than compact TRACE on this stroke, averaging 15.56 ms
versus 25.62 ms. From host submission through synchronization the
reduction was 17.92% (25.55 ms versus 31.13 ms). At the dig checkpoint,
EXAMM - 9 averaged 7,253 severe overlaps and compact TRACE had zero.
At lift, 4,551 and 8,584 grain centres respectively cleared 75 mm on
average. These physical differences matter when comparing the times.

## Reading the chart

Each DLL starts with the same 1,850,398-grain bed and 12-slat scoop.
Each stroke lasts 184 frames at 1/60 s per simulated frame. We average
three runs per solver. The first scene rotates by three places on each
repeat. Talus uses a different CPU representation. The chart compares
the eleven full-bed GPU solvers.

- **GPU time** measures each native solver callback, including its output
  copy. EXAMM - 8 and EXAMM - 9 run two learned transitions per frame.
  The others use eight nominal ticks plus any enabled local refinements.
  Each time bar starts at zero. The p95 column averages three within-run
  95th percentiles. The host records submission and synchronization times
  separately. These intervals can overlap the GPU work.
- **Lift** counts centres above 75 mm at frame 101. The bar scale runs
  from zero to the largest observed mean. This includes falling particles.
  There is no measured target for lift.
- **Severe overlaps** count distinct unordered pairs closer than half the
  sum of their radii. Dig and after-tip samples correspond to frames 74
  and 184. **Tray intrusions** count particles penetrating the rounded
  side or floor by more than 1 µm at frame 184.
- A zero count at one snapshot says nothing about earlier peaks. The
  [separate monitor](../../../Approaches/12-EXAMM-9/Check/Methods.md)
  samples all learned transitions in a fresh run. Compact TRACE is the
  local DLL, distinct from the model in the published Sand tests.

This comparison measures full solver throughput and selected geometric
errors. It does not measure rendering, isolated neural inference or
physical accuracy against real litter. The fixed stroke was used during
development. Repeats can reflect scheduling, clock changes, floating-point
order and background activity. [The earlier ten-solver study](../Solvers/README.md)
is a separate capture.

## Reproduce

Follow the [native benchmark instructions](../../../Approaches/12-EXAMM-9/Check/Methods.md)
using mode `3`. From the project root, pass its result directory to the
standard-library Python generator. A new capture replaces the local
comparison and six CSV tables. Use `--out FOLDER` for an independent copy.

```powershell
python -B Documentation/Media/AllSolvers/Plot.py Checks/Examm9/Bench/All
```

Run without a path to regenerate from the archived tables. The script
checks all 6,072 GPU intervals against raw timestamps, recomputes mean
and nearest-rank p95, checks 33 run slots and validates the 143 full-bed
snapshot rows. It prints the average host submission and completion
times for each solver.
