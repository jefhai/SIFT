# Full-bed comparison · 13 December 2026

[Interactive cross-sections and timings](results/Report.html) · [Run totals](results/summary.csv) · [Grouped means](results/comparison.csv) · [Method](Methods.md)

## Findings

**Keep local half steps enabled for both new scenes.** On all three input paths they reduced 99th-percentile penetration at the dig and total GPU time compared with the same model set to Off. Fewer predicted contacts later in the stroke helped offset the second local integration. TRACE showed a trade-off in settling. Auto increased its mean displacement over the last second by 20.9%. EXAMM - 3 finished with the lowest average GPU time, but the difference from EXAMM - 2 was only 4.9% in this sample.

| Scene | Substeps | Dig p99, µm | Dig pairs above 50% | Above 75 mm at lift | Hold RMS, mm | End p99, µm | GPU ms/frame |
|---|---|---:|---:|---:|---:|---:|---:|
| EXAMM - 2 | Original | 1,019.4 | 70,954 | 10,141 | 0.7763 | 191.1 | 23.65 |
| TRACE | Off | 415.9 | 1,571 | 6,869 | 0.2789 | 220.8 | 31.29 |
| TRACE | Auto | 247.4 | 11 | 8,714 | 0.3372 | 160.6 | 28.16 |
| EXAMM - 3 | Off | 431.0 | 2,999 | 9,392 | 0.3633 | 191.2 | 24.67 |
| EXAMM - 3 | Auto | 234.3 | 14 | 12,707 | 0.3589 | 134.1 | 22.48 |

Each entry averages one straight, one turning and one reverse stroke on a single starting packing. Counts are rounded. The 99th percentile is computed among overlapping pairs at each snapshot before averaging across paths. The 50% cutoff is penetration divided by summed radii. Hold RMS compares the centre of every grain at release and one second later. The pickup count includes all centres above 75 mm, including grains in flight.

| Severe pairs at the end of the dig | Straight | Turning | Reverse |
|---|---:|---:|---:|
| EXAMM - 2 | 65,823 | 73,723 | 73,317 |
| TRACE Off | 536 | 3,350 | 828 |
| TRACE Auto | 0 | 34 | 0 |
| EXAMM - 3 Off | 2,766 | 5,099 | 1,131 |
| EXAMM - 3 Auto | 0 | 43 | 0 |

The remaining severe overlaps in Auto were concentrated in the turning run at the dig snapshot. Counts here describe a single instant per stroke. A zero does not rule out interpenetration earlier or later. Both new models had zero pairs above 50% at the final snapshots. The [geometry table](results/geometry.csv) includes much more frequent smaller overlaps.

## Controls and limits

- The standalone C++ host loads actual DLLs and checks every initial position against the same bed. The five configurations use the same motion sequence, 12 slats, 244 frames and 1,952 nominal steps. Each Auto run split 497 ticks near the moving scoop. All 3,660 frames passed population, position, radius and controller checks. The solver counters reported zero allocation overflows.
- Matched comparisons use the same DLL with and without subcycling. The mean dig p99 fell 40.5% for TRACE and 45.6% for EXAMM - 3. Mean GPU time fell 10.0% and 8.9% respectively. The two new solvers differ from 04 in graph response, position correction and support logic too. The full change from 04 cannot be credited solely to the network or half steps.
- Each full trial covers 4.067 simulated seconds. On the RTX 5070 Ti the mean GPU time per trial was 5.77 s for EXAMM - 2, 6.87 s for TRACE Auto and 5.49 s for EXAMM - 3 Auto. Rendering and diagnostic readbacks are excluded. None sustained a 60 Hz physics frame budget. Workload varies with sleep, pickup and the trajectory. Background activity and atomic ordering can affect timings. Additional repeats and packings are needed to quantify uncertainty.
- The 30 cross-sections come from captured GPU buffers after constraint correction. Planes pass through the end-of-dig scoop centre at x = 66 mm for straight and −34 mm for turning and reverse. Each disc uses the intersection radius. The colour uses the largest relative overlap computed from neighbouring spheres, including neighbours outside the plane. Disc coordinates are rounded to 0.01 mm and radii to 0.001 mm. The [independent CPU scan](../../04-EXAMM-2/Dense3D/Geometry.md) uses unrounded 3D data for the table.
- This compares implementations under synthetic conditions. The simulator uses [compact local weights](../Training/README.md). The [published full-size network](../Reference/README.md) was tested separately on CPU. No sand-paper speedup is inferred. No measured litter calibration or claim of real-world accuracy follows.

Recheck the archived CSV files and regenerate the viewer from this directory with `node Analyse.cjs results --csv-only` and `node Report.cjs results`. The archive retains [capture hashes](results/captures.csv), plane data, trial inputs and counters. Recreate raw positions via [Methods.md](Methods.md).
