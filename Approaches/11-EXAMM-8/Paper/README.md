# Frozen EXAMM - 8 on the TRACE Sand tests

The litter model failed the 30% lower rollout error goal in both
dimensions. It overpredicts motion early and stops almost completely by
the end. This is a zero-shot transfer experiment. No Sand training data,
test labels or Sand-specific calibration entered the model.

## Selected model and earlier checkpoint

The final **Constraints** export adds training penalties for overlapping
neighbours and crossing surfaces, with some perturbed inputs. It retains
the same learned early gate as the earlier **Fit** export. Both evaluations
use frozen weights. Constraints adds no projection step at inference.

| Measurement | Constraints | Fit | TRACE v2 | 30% lower rollout target |
| --- | ---: | ---: | ---: | ---: |
| 2D mean rollout RMSE | 0.289375 | 0.294276 | 0.0933 | 0.06531 |
| 2D mean final RMSE | 0.242678 | 0.248655 | 0.1175 | |
| 2D mean 20-step RMSE | 0.043726 | 0.043363 | 0.0042 | |
| 2D mean deposit error | 0.510671 | 0.520013 | 0.0785 | |
| 3D mean rollout RMSE | 0.206123 | 0.215321 | 0.0989 | 0.06923 |
| 3D mean final RMSE | 0.183736 | 0.192255 | 0.1113 | |
| 3D median peak energy ratio | 4.078976 | 4.359248 | 0.992 | |

Compared with Fit, Constraints reduced mean rollout error by 1.67% in 2D
and 4.27% in 3D. The error fell on 25 of 30 and 99 of 100 trajectories,
respectively. The 2D short-window score worsened slightly.

TRACE values come from the single-run appendix tables A.3 and A.4 of
[TRACE v2](https://arxiv.org/html/2609.02991v2). The [Constraints comparison](Constraints/Frozen.json)
and [Fit comparison](Fit/Frozen.json) use their rounded numbers.
The energy ratio has an ideal value of one.
Only the EXAMM model ran here. CPU process times include file I/O and
startup and do not establish a GPU speedup over TRACE.

![Position error and energy over 300 predictions for Constraints](Constraints/Transfer.png)

The left panels use the earlier [EXAMM - 7 Graph](../../10-EXAMM-7/Paper/README.md)
as a local control. In 3D the final EXAMM - 8 error falls below Graph's
0.225996 even though its rollout average exceeds Graph's 0.187660.
The right panels compare with the reference Sand trajectories. The peak
of an average curve differs from the median of individual peaks in the
table. No TRACE time series was reconstructed from aggregate scores.
The [Fit chart](Fit/Transfer.png) shows the earlier checkpoint.

### Failure modes

| Diagnostic across 300 steps | 2D Constraints | 2D Fit | 2D reference | 3D Constraints | 3D Fit | 3D reference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Particle tracks | 38,104 | 38,104 | 38,104 | 996,690 | 996,690 | 996,690 |
| Centres ever outside | 7,100 | 14,033 | 63 | 108,724 | 255,615 | 399 |
| Centres outside at the end | 2 | 17 | 30 | 9 | 26 | 298 |
| Identical coordinates at steps 299 and 300 | 37,616 | 38,104 | 74 | 966,617 | 996,677 | 30,588 |

Constraints reduced the number of tracks going outside on all 130
trajectories. The total fell by 49.40% in 2D and 57.47% in 3D compared
with Fit. Both counts remain far above the reference.

A final containment check misses most boundary crossings. Each track
counts once if its centre goes beyond any metadata face, with no radius
inset. Exact equality on the final step measures static output in the
saved float32 coordinates. It does not determine which gate stopped a
particle. These are additional diagnostics. See the [2D rows](Constraints/Frozen-2/trajectories.csv),
[2D reset rows](Constraints/Frozen-2-short/trajectories.csv) and [3D rows](Constraints/Frozen-3/trajectories.csv).

## Transfer assumptions

[Frozen.cpp](Frozen.cpp) compiles [Motion.hlsl](../Motion.hlsl) and
[Gate.hlsl](../Gate/Gate.hlsl) as C++ and imports the training feature
code through [Window.cpp](../Train/Window.cpp). The [Constraints record](Constraints/Provenance.json)
and [Fit record](Fit/Provenance.json) pin the motion weights, shader, gate,
executable and compiler.
The program rebuilds the observation graph from predicted positions.
The learned early gate uses the previous displacement magnitude, nearby
maximum displacement, signed gap and zero surface movement. An inactive
node gets zero displacement and cleared recurrent state. An active node
applies the frozen recurrent model and its learned output gate. Position
changes only by the model displacement. There is no gravity term, damping,
projection, wall impulse or postprocessing of the prediction.

The harness translates the metadata bounds to a box of side 0.8 in 2D
or 0.6 in 3D. Sand supplies material points without grain radii. The
same nominal radii as EXAMM - 7, 0.0036 and 0.0068 respectively, map to
1 mm. The model sees the nearest static face and inward normal. 2D
omits the z faces and z motion. The first displacement comes from the
two seed coordinates and subsequent displacements come from the network.
Hidden state starts at zero.

**The time scales differ.** One 120 Hz model interval predicts one
400 Hz data interval. There is no compensating time rescaling. A
300-step prediction thus requests 2.5 seconds of learned dynamics over
0.75 seconds of reference motion. The time mismatch, the change from
discrete grains to material points, and transfer from panel interaction
to a fixed box limit interpretation. A follow-up could train with an
explicit interval input and test unit conversion on reserved training
scenes before repeating the benchmark.

## Reproduce

Use the [shared test data and harness](../../09-EXAMM-6/Paper/README.md),
LLVM-MinGW, Python and NumPy. Pillow is only needed for the chart.
From the project root, choose an unused output folder.

```powershell
$src = 'Approaches/11-EXAMM-8/Paper'
$data = 'Checks/Examm6/paper-input'
$out = 'Checks/Sand8'
python -B "$src/Run.py" --compiler clang++.exe --data $data --out $out --workers 2
python -B "$src/Plot.py" $out
```

For the original Fit checkpoint use a fresh output folder and append
`--fit` to the Run.py command. This builds an isolated copy from
[the archived weights](Fit/motion.json) without replacing the deployed model.

[Run.py](Run.py) verifies the shader against the export, compiles
the executable and runs the existing full-split evaluator and comparator.
They check file hashes and ordered particle counts against all 30 and
100 test scenes. Each long prediction starts with two frames. The
2D short test restarts from two known frames in each of 15 windows per
trajectory. The predictor receives no later reference coordinates.
Rollout RMSE averages the zero-error seed and 300 future errors. The
short score covers the 20 predictions of each reset. Results use
dataset coordinates and equal trajectory weights.
