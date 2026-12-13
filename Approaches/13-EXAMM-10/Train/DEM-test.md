# EXAMM - 10 on the 100 reserved DEM scenes

**DEM-only predicted the early indirect response best.** Hybrid had the lowest mean position error at the final step, driven by one unusually large DEM-only error. The median and the paired case counts favour DEM-only. This test uses the synthetic [400 Hz corpus](../Data/README.md). It supplies no independent physical measurement of real litter.

## Closed-loop position and contact errors

[Test.py](Test.py) takes positions at frames 0 and 1 to initialize displacement, starts with zero recurrent state and predicts frames 2 through 96. Each prediction feeds the next observation. Only tool poses, dimensions, radii and box geometry are supplied after initialization. Every grain evaluates the network at the litter scale of 1 mm. The trained motion logit gates the proposal and both edge passes. A rejected grain still contributes to its neighbours’ observations. No deployment prefilter is used. Hybrid uses the [litter-specific edge coefficients](../Results/edge.md). The CPU code evaluates the frozen neural functions in float32.

For each scene the metric is the square root of mean squared Euclidean position error across its 144 grains. Columns labelled by step are averages of those scene errors in mm. Step 95 is 237.5 ms after initialization.

| Training | Step 1 | Step 16 | Step 64 | Step 95 | Median at 95 | 95th percentile at 95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DEM only | 0.098 | 2.055 | 5.309 | 5.945 | 5.488 | 7.649 |
| MPM only | 0.152 | 3.874 | 12.266 | 15.083 | 15.008 | 23.860 |
| Hybrid | 0.108 | 2.174 | 5.449 | 5.347 | 5.920 | 7.528 |

Hybrid reduced the mean by 0.598 mm against DEM-only and had lower error in 36 of the 100 cases. The [paired 95% bootstrap interval](../Results/DEM-paired.csv) for DEM-only minus Hybrid spans −0.219 to +2.090 mm. It resamples 100 matched cases with replacement 10,000 times using seed 4051. In case 0943 Compressed, DEM-only reached 81.045 mm and Hybrid 13.132 mm. Leaving that single case out as a sensitivity check changes the means to 5.186 and 5.268 mm respectively. All reported table entries retain that case. These intervals condition on the trained models and the chosen case mixture.

| Training | Pair overlaps above 50% | Centres inside a solid | Surface penetration over 1 µm |
| --- | ---: | ---: | ---: |
| DEM only | 0 | 0 | 1,030 |
| MPM only | 3,026 | 7 | 303 |
| Hybrid | 0 | 2 | 879 |

These counts combine all 14,400 grains at step 95. An unordered grain pair counts once if overlap exceeds half its summed radii. Solid distances include panels, walls and floor. Skin penetration counts centres less than a radius minus 1 µm from the closest surface. These endpoint counts can miss earlier violations. Hybrid had one severe pair at step 32. The support tests on isolated surfaces therefore cannot certify containment in moving beds.

[Per-scene observations](../Results/DEM-test.csv) and [summaries by horizon](../Results/DEM-summary.csv) include all seven checkpoints.

## Driven versus stationary response

The 30 pulse scenes have a simultaneous stationary DEM clone. For this separate test, each model sees the common frame-zero positions with zero initial observed displacement and memory. One rollout follows the actual pulse, another holds the starting pose. At every checkpoint, subtracting stationary from driven positions estimates the displacement caused by the intervention. The teacher target accumulates the corresponding differences from `transfer.bin`. Both model branches start without the teacher’s subframe velocity and spin.

The table uses only grains reached through a time-ordered chain of changed grain forces **without any force from the plate in either teacher branch up to that checkpoint**. Eligibility changes with time. Each row pools the same receiver IDs across models. Errors use the square root of mean squared 3D response error across those IDs. The zero-response column gives the error of predicting no effect anywhere.

| Step | Time | Receivers | Zero response | DEM only | MPM only | Hybrid |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 10 ms | 2,581 | 0.607 mm | 0.393 mm | 0.592 mm | 0.534 mm |
| 16 | 40 ms | 2,554 | 3.116 mm | 1.731 mm | 2.511 mm | 2.047 mm |
| 96 | 240 ms | 2,098 | 5.909 mm | 5.523 mm | 7.422 mm | 6.619 mm |

At step 4, DEM-only reduced error by 35.2% against zero response. It underestimated magnitude with an RMS response of 0.375 mm compared with the teacher’s 0.607 mm. At step 96 the reduction was only 6.5%. Hybrid and MPM-only were respectively 12.0% and 25.6% worse than zero at that horizon. A reasonable early response does not establish stable transmission over longer intervals.

The [receiver summaries](../Results/DEM-transfer-summary.csv) also include `also_clear`. This stricter screen requires the predicted grain to stay clear of the plate in both model branches up to the current step. At each step the smaller endpoint gap must exceed 0.02 mm plus half the relative travel. This screens straight segments under constant plate orientation. It cannot exclude within-step curves or a learned direct response to a nearby plate. At 10 ms DEM-only retained 2,508 screened IDs and reduced RMSE by 34.3% against the corresponding zero prediction. Screened subsets differ by model. Only the teacher’s microstep logs establish physical contact paths.

[Per-pulse sums](../Results/DEM-transfer.csv) store squared response magnitudes, squared error and dot product for each group. Pooled cosine uses the concatenated response vectors. Reduction against zero is one minus the ratio of response error to teacher RMS. Empty groups contribute zero counts and sums.

## Reproduce

After regenerating the corpus and finishing all 14 training epochs, retain the terminal logs in the work directory as `fit-DEM.log`, `fit-MPM.log` and `fit-Hybrid.log`. From the project root run

```powershell
python -B Approaches/13-EXAMM-10/Train/Test.py Checks/Examm10
```

The script checks completion before scoring each model. It records [weight digests](../Results/DEM-weights.csv) over the concatenated motion and edge JSON bytes. No held-out trajectory is used for fitting or model selection.
