# EXAMM‑13 | Carrying a granular load without excessive compression

**Proposed experiment · 13 December 2026 · SIFT**

Can a shared recurrent network carry a dense load at speed, preserve its packing and reproduce the rebound and drainage measured by an independent reference? Keep the original abrupt stop. A credible result must survive a different tool, load and stopping height.

## Why start with training fidelity

I checked the deployed code and the training split before proposing a new topology. [Reproduction script](Planning/CheckAssumptions.py) · [Results](Planning/Checks.txt) · [Lift findings and remaining work](README.md)

| Finding | Evidence | Implication |
|---|---|---|
| Moving surfaces enter the training penalty twice | On 27,174 unique near-face transitions in 80 rising plate training scenes, inserting the recorded displacement into the existing depth calculation gives a mean **0.5271 mm**. The measured endpoint depth is **0.0091 mm**. In 25,118 examples the discrepancy exceeds 0.1 mm. | Correct the target geometry first. This particular error can reward excessive upward travel. Its effect on the full pile is unmeasured. |
| Deployment shrinks the first motion prediction | A lift at 0.26 m/s advances **0.650 mm per 400 Hz step**. The current output transform maps an otherwise exact 0.650 mm proposal to **0.440 mm**. Its upper limit is 0.467 mm. | The two subsequent learned exchanges can supply the difference. Measure how much they supply, especially away from direct contact. |
| Training misses much of the size distribution | The inherited DEM data use radii of 0.72–1.17 mm. The seven shipped radii span 0.545–1.531 mm. **51.29% of grains and 44.60% of mass** lie outside the training interval. | Sample the actual distribution and keep results by radius and size ratio. Test this separately from changing lift duration. |

[Window extraction](../13-EXAMM-10/Evolution/Window.cpp) measures the old centre against the next surface pose. [The loss](../15-EXAMM-12/Train/Core.py) then subtracts wall travel again when evaluating the proposed movement. On the selected horizontal faces, counting travel once agrees with endpoint geometry within 0.000001 mm. For rotating surfaces and changes of nearest face, recompute the signed distance at the proposed endpoint. This check uses the reference displacement to audit scoring. It does not measure model error. [The exported head](../13-EXAMM-10/Train/DEM/Bed.hlsl) is applied in [the runtime](../15-EXAMM-12/Contacts.hlsl) and omitted by the motion training objective.

## Experiment order

### 1. Isolate the cause on identical loads

- Freeze EXAMM‑12, compact TRACE and Grain GPU. Use an instrumented copy in a separate build. Log motion along the support normal before and after the output transform, after each exchange, and at publication. Include skipped updates, boundary travel, peer IDs and active routes. Use a clean binary for timing.
- Start with one grain, a shallow bed and a deep bed on a plate. Replay identical states at 0, 0.13, 0.18, 0.20 and 0.26 m/s. In the constant-speed control, give every grain and every boundary the same extra velocity and compare relative motion. Then stop, continue past the usual height, brake gradually, shake and withdraw support.
- Compare the frozen DLL with a reproducible refit. On the same windows, seeds and update budgets, cross **old versus endpoint loss** with **old training output versus the actual deployed output during training**. Export all four with the same old runtime transform. This isolates scoring and deployment mismatch.
- From the corrected training branch compare a fixed width, learned width and an unsquashed diagnostic. Reject unstable extrapolation. Measure when the pile begins to compress and whether correcting the proposal reduces the burden on the later exchanges. Do not insert a compensating lift velocity.

### 2. Expand the independent reference corpus

Use double-precision DEM with spin and tangential history. Recheck timestep convergence on the smallest grains, heavy corners and sudden releases. Compare the existing 80 microsteps per observation to 160 and 320 on difficult cases, including the entire rebound. Report sensitivity to contact stiffness independently. Numerical convergence alone cannot establish real-material fidelity.

1. Start with 64 paired pilot configurations. Cross the old and shipped radius mixes with short and sustained transport. Keep initial packing fraction, loading and motion matched where possible. Record differences in initial mass.
2. Extend to flat and inclined lifts, perpendicular and sloping wall junctions, slots, perforated plates, changing neighbours, reversals and long holds. Include 400 ms of transport and at least 400 ms after release. Vary depth, direction, friction, speed and braking time. Keep the existing flight and pulse examples.
3. Give each input a stable directory such as `Data/Inputs/0001-FlatLift-train/`. Store seed, geometry, material, command trace, initial state hash, reference settings and split. Keep related branches and all windows together. Reserve unseen geometry and motion families before fitting. The SIFT scoop stays out of training. The previous audit stroke is a regression check. Add an unseen full-bed stroke for final evaluation.

### 3. Train the network on its own evolving pile

Start from the existing two-state motion graph. Compare independent fits with joint training of grain motion, pair messages, surface messages and pooling. The earlier [exchange fit](../15-EXAMM-12/Train/Edge.py) uses four steps with reference increments. Its higher-penalty variant performed worse on the full sweep.

- Roll forward on predicted positions and histories for 8, 32 and 128 steps. Rebuild neighbours from predictions, reproduce the deployed scheduling, state resets and both message passes. Use truncated gradients and evaluate complete uninterrupted trajectories.
- Score trajectory and relative-velocity errors, excess overlap and its duration, support loss, rebound, drainage, rest drift and energy change relative to DEM including moving-boundary work. Use the reference rebound as the target. Suppressing all motion can produce a misleadingly good overlap score.
- Run a fresh [EXACT/EXAMM search](../13-EXAMM-10/Evolution/README.md) against an equal-budget fixed-topology refit, a small fixed GRU and a memory-reset control. Compare one persistent sender with a second compression-sensitive sender only if the measurements show unresolved load transfer. One extra full 16-byte slot costs 29.6 MB before traffic. Use three or more matched seeds.
- Measure GPU cost for each generation’s finalists. Keep candidates that improve validation physics at a competitive measured cost. Log mean, P95, busy phases, state bytes and measured bandwidth where counters permit. Label estimates. Verify CPU and shader agreement before final selection.

## Proposed acceptance criteria

**Accuracy.** On frozen independent fixtures, aim for at least 30% lower mean per-scene position RMSE than compact TRACE using the same initial states, fixtures and observation times. Report uncertainty by scene family, and compare against EXAMM‑12 as well. Require no meaningful regression in velocity, mass retention, rebound, pulse onset or stability under preregistered tolerances based on reference refinement and baseline repeat variation. If a reference fixture cannot be run through both models, report it separately.

**Full bed.** Replay 1,850,398 grains with both 12 and 21 slats and unseen strokes. Use solver-sampled poses, matched grain IDs and measured mass flux. Track the share of carried mass with any overlap deeper than 10% of combined radii throughout transport. Report its time average, peak and value at the stop. Provisional stop targets derived from 70% of the observed local TRACE shares are **18.3% for 12 slats** and **50.6% for 21**. Also track pairs over 50% and their lifetimes separately. Screen for premature unloading, material going through solid surfaces and sticking in air. A lower load cannot by itself count as improved physics.

**Responsiveness.** Remeasure interleaved runs on the same GPU with matching simulation time. Use at least six paired runs with alternating order. The proposed timing thresholds are 70% of fresh compact TRACE times. The [archived timings](../../Documentation/Media/Solvers12/README.md) give these planning estimates.

| GPU milliseconds | Compact TRACE | EXAMM‑12 | EXAMM‑13 target |
|---|---:|---:|---:|
| Whole stroke mean | 25.37 | 15.62 | ≤17.76, preserve the current mean within repeat variation |
| P95 frame | 37.70 | 28.77 | ≤26.39 |
| Sweep mean | 34.01 | 25.49 | ≤23.81 |
| Lift mean | 32.50 | 23.85 | ≤22.75 |

Time input-to-visible-response separately. Grain GPU at 12.18 ms mean remains a stretch target. Preserve EXAMM‑12’s paired shake tests, its 352-grain release test, its 264-ID pre-impact error, and the ordinary and shaken withdrawal checks. Report the 22-layer delay explicitly.

**Scope and release.** Package a separate EXAMM‑13 DLL and menu scene. Preserve prior solvers and publish configuration, training provenance, unsuccessful variants and paired plots. Keep dynamics learned. Geometry queries, indexing and scheduling remain explicit infrastructure. Do not add an analytical impulse, projection or post-stop clamp. The authors’ TRACE Sand protocol is a separate comparison. Claim improvements there only after testing the matching model and evaluation protocol.

## Reproduce the planning checks

From this directory with generated EXAMM‑10 training data in the sibling Checks directory and the shipped EXAMM‑12 bed, run the following with Python and NumPy.

~~~powershell
python -B Planning/CheckAssumptions.py --samples ../../../Checks/Examm10 --bed ../../Assets/StreamingAssets/Approaches/15-EXAMM-12/Bed.bin
~~~

The check selects rising horizontal plate faces with wall travel above 0.01 mm, initial absolute gap to the next pose below 1 mm and final absolute gap below 0.25 mm. Both centres must project inside the plate face and remain above it at the new pose. Repeated windows are deduplicated by scene, step and grain. All 80 training lift scenes contribute. No held-out trajectories are used.
