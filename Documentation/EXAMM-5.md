# EXAMM - 5 research plan

The [implemented scene and test results](../Approaches/08-EXAMM-5/README.md) are available under approach 08. The original comparison and targets below establish the starting point. The [first hardware screen](../Approaches/08-EXAMM-5/Results/README.md) covers 30 trials across three paths, with a separate kernel profile and [interactive results](../Approaches/08-EXAMM-5/Results/GPU/Report.html). The measured time and overlap targets remain unmet.

**Beat TRACE by 30%.** We interpret this as using at most 70% of TRACE's GPU time per equal interval of simulated time on each scoop path while matching or improving physics accuracy. That corresponds to 1.43× throughput. This is a proposed definition of “better” for the project.

## Measured starting point

The [paired comparison](../Approaches/07-EXAMM-4/Check/target.csv) used the installed desktop DLLs on an RTX 5070 Ti, all 1,850,398 grains in the same bed, 220 frames per trial, eight nominal steps per frame, two trials per solver and path, and reversed order on the repeat. TRACE ran with automatic substeps. Its code and assets were unchanged.

| Path | TRACE GPU ms/frame | EXAMM - 4 GPU ms/frame | EXAMM target | TRACE / EXAMM - 4 dig p99 overlap | TRACE / EXAMM - 4 severe pairs |
|---|---:|---:|---:|---:|---:|
| Straight, 12 slats | 24.90 | 26.21 | ≤17.43 | 0.214 / 0.970 mm | 0 / 58,776 |
| Tilted, 7 slats | 27.69 | 37.69 | ≤19.39 | 0.290 / 1.105 mm | 44 / 101,039 |

EXAMM - 4 used 5.2% more GPU time on the straight path and 36.1% more on the tilted path. Reaching the timing goal requires cuts of about 33.5% and 48.6% from EXAMM - 4. Its smaller hold displacement and higher lift counts are differences in behavior. They cannot establish better fidelity without reference outcomes.

These targets use the [compact local TRACE scene](../Approaches/05-TRACE/README.md). The research baseline needs an independent audit against the authors' implementation, model dimensions, inputs, checkpoint and published task. Keep that evaluation separate from the full-bed benchmark. The two native solvers have different boundary and contact laws. A full-simulation result alone cannot establish an architectural advantage over the published TRACE model.

## Proposed first milestone

**First experiment** — can a small recurrent network improve the impulse of a rotating grain pair over one simulation step, at the same GPU budget as a purely analytical solver with the same contact history?

Preserve EXAMM - 4 as the baseline. Continue to advance every grain in the bed. Keep gravity, mass, inertia, collision geometry, contact detection, normal non-penetration and the friction limit analytical. Use a shared network to predict a bounded correction to the analytical impulse. The first milestone is a headless comparison on small patches taken from the moving scoop. A new interactive scene should follow evidence that the correction helps.

## Why this experiment comes first

- In the [EXAMM - 4 data](../Approaches/07-EXAMM-4/Data/README.md), a 64-sample history covers 128 µs. One simulation step covers 2,083 µs. A moving slat can create and lose a contact within that step. A force at one instant cannot describe its total effect.
- In the [small student's test results](../Approaches/07-EXAMM-4/Evolution/Results/families.csv), the spinning-impact case contributed about **84% of total absolute normal-force error**. This is the sum of row count × normal MAE for that case divided by the same sum over all cases. It accounts for only 1,536 of 22,912 rows. Investigate clipped overlap and approach speed separately from errors caused by incomplete history.
- In the [first](../Approaches/07-EXAMM-4/Check/final/summary.csv) and [second](../Approaches/07-EXAMM-4/Check/confirm/summary.csv) tilted runs, 101,814 and 102,027 pairs overlapped by more than half their combined radii at frame 74. The mean GPU cost across both trials was 37.17 ms/frame, including 60.04 ms/frame during frames 42–74 and 35.43 ms/frame during frames 161–220. The isolated 3.887 µs inference benchmark repeats eight histories and excludes the cost of finding, rotating and retaining millions of contacts.

## Experiment design

1. **Capture local patches.** Save the edge of a moving slat, the inside corner and rail, a compressed pocket, and a free bed surface. Include guard grains and their boundary motion. Record grain IDs, material, spin, full spring vector and contact birth and separation times. Keep newly generated packings, material combinations and scoop paths blind to all selection runs.
2. **Integrate one simulation interval.** Use double-precision DEM with 1,042 equal substeps per 1/480 s, then repeat a subset at twice that resolution to check convergence. Export the integrated normal impulse, the two shear components in a transported contact frame, angular impulse and energy balance including work by the scoop. Preserve contact births and deaths inside the interval. Also generate labels at half and quarter simulation steps.
3. **Run matched controls.** Compare the new analytical baseline, a fixed GRU, EXAMM trained only on DEM, and EXAMM trained with DEM and teacher targets. Use identical features, storage, impulse bounds, budgets and at least three training seeds. Score multi-step rollouts on held-out validation patches. Preserve impact, loaded-rest and free-flight tests. Evaluate the blind cases once after freezing the winners.
4. **Resolve fast tool motion.** Trigger smaller substeps near the scoop using swept motion relative to grain radius and predicted closure. Include a halo of neighbours and apply pair impulses consistently across the patch boundary. Test this change with the analytical control before adding a network. Limit positional correction separately from vertical velocity support.
5. **Measure the entire GPU path.** Time grid creation, neighbour lookup, contact-history reads and writes, spin and spring transport, inference, projection and output separately. Measure physical memory traffic with GPU counters where available. Compare frozen kernels in alternating order on all 1,850,398 grains. Report frame-time distributions and simulated seconds per real second.

## Proposed decision criteria

Use the measured TRACE results above as a first screen. Require no regression in p99 overlap at dig and hold, severe-pair count or free-flight drift, zero contact-cache overflows, and the existing 56 loaded-rest and 128 passive-impact checks passing. The tilted severe-overlap count must approach TRACE's 44 pairs. Cutting it in half would be insufficient. Test the adaptive integrator first, then add the learned correction.

For acceptance, repeat paired trials on fresh packings and strokes with alternating solver order and several seeds. Require a time ratio of at most 0.70 on each path with a conservative confidence interval. Require no loss against TRACE on held-out displacement, shear impulse and energy error relative to the same high-precision DEM reference, with scoop work included. Compare matched analytical and learned variants under identical boundary rules to isolate any gain due to EXAMM. Validate retained mass and discharge against physical litter before claiming real-world accuracy.

If adaptive substeps account for the improvement, credit the integrator. Only attribute an advantage to EXAMM or the teacher when the corresponding matched comparison supports it.
