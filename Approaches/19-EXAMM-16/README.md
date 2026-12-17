# EXAMM‑16 · friction as a material input

> **Active model · CPU EXAMM.** The friction cell now comes from [native EXACT](../NativeContacts/README.md). [Genome 249](Train/Native/winner.json) has 16 hidden nodes, 257 active parameters and four recurrent values. [The shader](Train/Native/FrictionNet.hlsl) uses the evolved connections. The EXAMM‑13 motion backbone stays frozen. The 550-window audit gave 0.383 mm position RMSE and 0.728 mm end-position RMSE. See the [audit](Train/Native/audit.json) and [training command](../NativeContacts/README.md#reproduction).
>
> The earlier training scripts, results and weights outside `Train/Native` are historical. They remain available for reproducibility.

EXAMM‑16 adds a trained recurrent contact response to [EXAMM‑13](../16-EXAMM-13). It runs as a separate native Windows DLL and D3D11 scene. The experiment asks whether one set of weights can predict sliding and rotation across different materials. All results here are synthetic. The preset values have no measured calibration to a particular brand of litter.

## Try it

From the SIFT desktop menu choose **EXAMM – 16** or press **F11**. Open **Friction** or press **Tab**. The simulation pauses while the panel is open. **Done** resumes with the new values. Refill with **R** to compare identical starting positions. **Defaults** restores the material. This scene supports the scoop.

| Input | Default | Range | Meaning |
|---|---:|---:|---|
| Grain static friction μs | 0.56 | 0.25–0.95 | Resistance at the onset of sliding |
| Grain sliding friction μk | 0.448 | 0.35 μs to μs | Absolute kinetic coefficient. Changing μs can bring μk back into range. |
| Scoop and tray multiplier | 0.68 | 0.35–1.35 | Scales both friction coefficients in the teacher for wall contacts. The network receives the multiplier only for walls. |
| Rolling resistance | 0.02 | 0–0.12 | Dimensionless rolling torque coefficient defined by the contact teacher |

## What runs on the GPU

The frozen EXAMM‑13 backbone proposes translation using its existing motion, support, air and message networks. The new [contact branch](Friction.hlsl) receives material values, contact type, compression, approach speed, slip, rotational speed, alignment and four recurrent values. The current recurrent tanh network predicts four bounded gains for tangential velocity and spin updates. The recurrent state follows the delayed edges in the [evolved graph](Train/Native/winner.json).

The DLL handles scheduling and material values. Shader code finds neighbors and boundaries, transforms into contact coordinates, applies the learned gains with reduced-mass weighting and integrates motion. There is no runtime Coulomb friction solve. Unity renders the state and provides controls.

This is a reduced model. Each moving grain tracks a single friction contact per sample, preferring a surface within 0.012 mm and otherwise the closest eligible grain. Peer IDs and coarse floor, scoop and rim keys determine when to reset contact history. Rotation is stored as angular velocity times radius. Sleep follows the original motion decision and clears spin. Contact choices need not be reciprocal. Multi-contact torque balance, energy conservation and exact sticking are not guaranteed. Storage increases by three float4 buffers per grain, about 88.8 MB at full count.

## Historical local contact results

The [data guide](Data/README.md) describes the 400 Hz fixtures. We tried widths 8, 12 and 16 with a teacher-forced stage followed by autoregressive rollouts. The first 330 development cases showed excessive sensitivity when static friction changed at fixed sliding friction. We added paired training and selected update 1,650 of 1,800 using [validation](Results/refine.csv). The [sensitivity check](Train/Sensitivity.md) found fewer false responses, with a small decline in detected effects.

The final [audit](Results/audit.csv) uses 550 fresh 120 ms histories from 50 forcing conditions and 11 withheld profiles. The control uses the same trained branch, initial conditions and applied loads with all four material values set to the defaults. Position error is the RMS of the accumulated signed tangential speed error times the sample interval.

| Input to frozen model | Position RMSE (mm) | End position RMSE (mm) | Speed RMSE (mm/s) | Spin surface speed RMSE (mm/s) |
|---|---:|---:|---:|---:|
| Fixed defaults | 2.560 | 4.887 | 47.58 | 53.87 |
| Supplied material | 0.523 | 1.061 | 11.49 | 13.88 |

Knowing the material reduced position RMSE by 79.6% in this comparison. This measures sensitivity to the correct inputs within one synthetic contact model. It cannot establish superiority over EXAMM‑13, TRACE or measured material dynamics. The [inverse experiment](Train/Identification.md) found unreliable recovery of static and surface coefficients from short motion histories. The controls take user-supplied values.

## Full-bed test

[Benchmark procedures and D3D11 parity](Bench/README.md) · [timing](Results/FullBed/summary.csv) · [checkpoints](Results/FullBed/checkpoints.csv) · [deposit profiles](Results/FullBed/slopes.csv)

A single RTX 5070 Ti ran the same 267-frame scoop path for each setting with all 1,850,398 grains. GPU times cover one eight-tick command, including the output copy. CPU analysis, rendering and readback are excluded.

| Solver | Mean GPU ms/frame | p95 ms | Pairs over 10% overlap at lift | At shake |
|---|---:|---:|---:|---:|
| EXAMM‑13 | 15.69 | 31.81 | 69,230 | 68,085 |
| EXAMM‑16 defaults | 15.44 | 28.73 | 79,407 | 78,559 |

All nine runs passed initial-state, sample-count, finiteness and radius checks. No checkpoint exceeded the floor or side leakage tolerance of 1 µm. **Deep overlap got worse** by 14.7% at lift and 15.4% at shake. These counts are pairs, not fractions of grains. End-of-shake mass above 75 mm changed from 26.8 g at the low preset to 50.3 g at the high preset. Defaults yielded 31.8 g and the repeat yielded 32.7 g. The same-setting repeat differed from the first run by up to 13.31 mm RMS across particle IDs at checkpoints. Individual trajectories diverge, so the short sweep cannot isolate every coefficient or establish a speed advantage.

An earlier implementation let residual spin wake inactive grains and took about 141 ms per frame. We rejected it. The current build keeps EXAMM‑13’s sleep decision. The next physics test should train on simultaneous contacts under sustained loads, then repeat the overlap measurements and compare against independent bulk measurements.

## Reproduce the historical baseline

From this folder with Python, NumPy and CPU PyTorch, run the following commands. The frozen model allows the last three checks without retraining. Fitting overwrites generated weights, shader code and metrics.

~~~powershell
python -B Train/fit.py
python -B Train/refine.py
python -B Train/sensitivity.py
python -B Train/identify.py
python -B Train/audit.py
~~~

At the SIFT project root run `./Tools/Build-EXAMM16.ps1 -Compiler clang++.exe` with LLVM-MinGW on Windows. Build the Unity 6000.5.6f1 player with `Assemble.Build`. The [benchmark guide](Bench/README.md) covers native replay and the CPU to HLSL check. Run `Play/Sift.exe -force-d3d11 -sift-friction-check <output-directory>` to exercise scene entry, nondefault coefficients, a scoop stroke and refill. The automated check sets coefficients directly and reads back the grains. Camera captures can omit the settings overlay in a hidden window.
