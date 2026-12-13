# EXAMM - 7 · Sand accuracy and kinetic energy

These plots apply the measurement design of [TRACE v2, sections 3.3–3.5](https://arxiv.org/html/2609.02991v2#S3.SS3) to the frozen **Graph** solver. The reference is the original MPM data. All prediction curves come from EXAMM - 7. The published TRACE curves are absent.

| Figure | Readout |
| --- | --- |
| [8 · 2D position and deposit](Figure8.svg) | Reinitializing every 20 steps gives a mean RMSE of 0.00730. Uninterrupted predictions rise to 0.17236 over 300 steps. The right panel uses a logarithmic scale. Its radius marker applies only to position errors. |
| [9 · 2D energy and parity](Figure9.svg) | At step 300 median predicted energy remained at 26.8% of the scene reference peak. Median reference energy fell to 0.03%. The scatter includes all 9,000 scene and step pairs, grouped into eight consecutive time bins. |
| [12 · 3D position and energy](Figure12.svg) | The median ratio of predicted to reference peak energy was 2.014. This is the median of 100 individual peak ratios. The peak of the median curve is a different statistic. |

## Methods

The [shared evaluator](../../../Approaches/09-EXAMM-6/Paper/README.md) starts each rollout from frames 0 and 1. The time axes show predictions 1–300. Long summary means include the zero-error seed state to match the public 2D scoring convention. The short protocol averages the 300 predictions across 15 windows. Deposit error combines absolute height and horizontal span differences divided by the box width. Lines and boxes summarize scene medians and the 25th–75th percentiles.

Kinetic energy uses squared displacements between consecutive positions, summed across particles and axes with unit mass. The factor of one half and the shared timestep cancel after dividing both curves by the maximum reference energy in that scene. Projected displacements contribute to the measured energy. These results describe the [CPU discrete-grain transfer](../../../Approaches/10-EXAMM-7/Paper/README.md), with no spin or scoop.

## Reproduce

From the project root, run `python -B Documentation/Media/Accuracy/Figures.py` with Python 3.10+ and NumPy. It checks [2D scene data](Graph-2-series.csv) and [3D error trajectories](../Scaling/Graph-3-rmse.csv) against the [archived aggregates](../../../Approaches/10-EXAMM-7/Results/Sand) before drawing.

To recapture 2D data, provide the test files and the exact archived Graph binary. The capture verifies the executable digest, all scene scores excluding runtime, and the median and quartile curves. Fresh compilations may differ across toolchains.

```powershell
$fig = 'Documentation/Media/Accuracy'
python -B "$fig/Extract.py" --dim 2 --exe Checks/Examm7/Sand/Graph.exe --data Checks/Examm6/paper-input --work Checks/Publish/Accuracy
python -B "$fig/Figures.py" Checks/Publish/Accuracy
```
