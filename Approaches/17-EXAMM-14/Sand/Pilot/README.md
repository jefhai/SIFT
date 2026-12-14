# EXAMM‑14 · Sand plateau pilot

**Keep the first pilot checkpoint for each dimension.** Repeated validation reduced position error by 8.42% in 3D and 1.00% in 2D against the paused EXAMM‑14 parents. On a small check against the TRACE appendix, the 3D mean was lower, with three wins in six scenes. TRACE retained a substantial lead in 2D.

[2D checkpoint](Results/Confirmed/D2.json) · [3D checkpoint](Results/Confirmed/D3.json) · [Matched cases](Results/Matched.csv) · [Archived parents and trends](Seeds.json)

This is a short, separate Sand experiment. The 96-hour job remains paused at generation 134 in 2D and 133 in 3D. Its elapsed training time was about 32 minutes. We preserved the original training state, interactive litter solver and [published 130-scene results](../README.md).

## What changed

The 3D run went from generation 33 through 105 without a new composite record. Both dimensions set records again near the pause. Both selected models reached the previous limit of 1.09 grain diameters on the learned pressure radius. The input vector also encoded vertical relative motion twice, which can obscure compression when opposing contacts cancel.

* [Build.py](Build.py) builds separate original and pilot shaders. The pilot accumulates a signed radial approach speed across neighbours before directions can cancel. A learned mixing coefficient in the unused final readout slot controls how much of this signal replaces the duplicate input. We extended the pressure-radius range and allowed previously saturated response weights to move. Prediction remains in the GPU network.
* [Pilot.py](Pilot.py) runs five rounds per dimension. Each round compares six challengers and the incumbent on four shared training scenes stratified by particle count. The incumbent and the two strongest challengers see another six disjoint scenes. Replacement requires a better pooled quality score, no worse confirmation score and no increase in pooled position error or excursions. We removed GPU timing from ranking to reduce noise, held the number of exchange layers at three and measured runtime separately.
* [Planar.py](Planar.py) adds five 2D rounds to examine wider interaction ranges and coordinated normal, tangential and recurrent weight changes. This reduced 2D overlap depth to 4.59% but increased mean position error to 0.12912. We kept the earlier 2D checkpoint. The study used 690 training forecasts in total, with no automatic continuation.
* [Confirm.py](Confirm.py) rotates execution order and repeats 300-step validation on all 12 existing 2D scenes three times and all six existing 3D scenes twice. Ranking uses mean position error among candidates with improved or equal combined loss and excursion count. Repeated runs address variability in GPU neighbour accumulation, without increasing the number of independent scenes.

## Repeated validation

| Metric | 2D paused | 2D pilot | 3D paused | 3D pilot |
|---|---:|---:|---:|---:|
| Mean position RMSE | 0.12860 | 0.12731 | 0.10214 | 0.09355 |
| Overlap depth, % of diameter | 6.59 | 5.48 | 1.59 | 0.68 |
| Energy discrepancy, % of reference peak | 6.24 | 5.98 | 4.83 | 3.94 |
| GPU ms per prediction | 0.0744 | 0.0734 | 0.2470 | 0.2246 |
| Recorded centre excursions | 0 | 0 | 0 | 0 |

The selected 2D and 3D pressure radii were 1.162 and 1.217 diameters. Their input mixing weights were 0 and 0.155. **The selected changes were in the learned readout.** The 252 recurrent core parameters stayed unchanged despite proposals that adjusted them. In the [3D feature control](Results/Round1/Valid3.json), disabling the new input moved RMSE from 0.09353 to 0.09364. This small difference is insufficient to attribute the overall gain to that feature. The experiment also changed several readout weights together.

Overlap is the mean penetration depth among overlapping pairs, averaged across frames and scenes with zero for frames without overlap. It is distinct from the fraction of overlapping pairs. Screening samples every 30 predictions. Validation and the matched check measure every prediction. The 3D mean clears the 1% target, while some scenes still exceed it. Wall-clock and GPU measurements include workload effects from divergent particle trajectories. These are local RTX 5070 Ti results.

## Small matched check

| Sand dataset | Cases | EXAMM‑13 | TRACE authors | EXAMM‑14 paused | EXAMM‑14 pilot | Pilot wins vs TRACE |
|---|---:|---:|---:|---:|---:|---:|
| 2D | 6 | 0.19558 | **0.07332** | 0.10775 | 0.10289 | 1 / 6 |
| 3D | 6 | 0.20800 | 0.11927 | 0.10365 | **0.09967** | 3 / 6 |

[Check.py](Check.py) selects the midpoint of each of six particle-count bands per dimension. [Report.py](Report.py) verifies particle counts, checkpoint identity and the two runs per case before averaging. Both runs used the same pilot weights. The [EXAMM‑13 archive](../../../16-EXAMM-13/Table5/Results/scenes.csv) uses its litter checkpoint. [TRACE values](../../../14-EXAMM-11/Authors/Results/appendix.csv) come from the rounded per-scene numbers in [Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2#A1.T3). We did not train either baseline here.

Each scene contributes equally. Position error averages particle RMSE over 300 predictions and the known second input frame. Each model gets the same starting positions. These cases were part of prior SIFT evaluations. A small development subset cannot establish general superiority, a 30% gain, or performance on litter. Keep the other test cases out of follow-up tuning.

## Reproduction

Prepare the [verified training and validation inputs](../../Data/README.md) and [test binaries](../../../16-EXAMM-13/Table5/README.md#reproduce). Use Windows, a D3D11 GPU, Python with NumPy and LLVM-MinGW. Start in this directory and supply a fresh work folder. The [snapshot script](Snapshot.py) produced the included parents from the paused archive. Reproduction uses the included file directly.

~~~powershell
$w = 'D:/Sift14Pilot'
$data = 'D:/Sand14'
$test = 'D:/TestBins'
python.exe -B Build.py clang++.exe "$w/Bin"
python.exe -B Pilot.py "$w/Bin" $data "$w/Round1"
python.exe -B Check.py "$w/Bin" $data $test "$w/Round1"
python.exe -B Planar.py "$w/Bin" $data "$w/Round1" "$w/Planar"
python.exe -B Confirm.py "$w/Bin" $data "$w/Round1" "$w/Planar" "$w/Confirmed"
python.exe -B Check.py "$w/Bin" $data $test "$w/Confirmed"
python.exe -B Report.py $w
~~~

The archive audit assumes identical selected pilot weights in the two matched runs and an unchanged recurrent core. Selection can vary on another GPU. If those assumptions fail, retain separate measurements. Use the pilot shader with the new checkpoints. The long-run shader ignores the new input coefficient, and the old mutation limits would clip the fitted radii.

The next 2D experiment should measure spreading and settling under different packing densities on training scenes. Select for both motion and overlap. Further increasing the contact radius alone traded away accuracy in this pilot.
