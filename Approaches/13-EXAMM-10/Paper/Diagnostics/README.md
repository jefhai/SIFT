# Where the frozen Hybrid Sand trajectories drift

This is a post-hoc diagnostic of test scenes **1, 11 and 21** in each dimension. The same frozen CPU executable receives only the two recorded seed frames. No weights or solver code changed. The six selected trajectories illustrate failure modes. They provide no estimate of accuracy on physical sand.

## Two different patterns

In 2D, the predicted clouds end too low and spread too little vertically. The average vertical centre at 300 steps was 1.49 cm above the lower bound versus 6.77 cm in the recordings. In 3D the mean error is dominated by large bulk offsets. Two clouds stayed much higher than their recorded states. The remaining 3D scene ended lower.

| Dimension | Step | Position RMSE (mm) | Centre error (mm) | Centred RMSE (mm) | Centre height (mm) | Gyration radius (mm) | RMS speed (m/s) |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| 2D | 1 | 0.005 | <0.01 | <0.01 | 456.5 / 456.5 | 192.2 / 192.2 | 2.842 / 2.841 |
| 2D | 20 | 31.8 | 12.9 | 28.5 | 490.6 / 489.9 | 221.2 / 227.2 | 2.249 / 2.654 |
| 2D | 80 | 265.3 | 99.0 | 235.9 | 330.8 / 414.5 | 239.9 / 280.3 | 2.309 / 1.688 |
| 2D | 150 | 278.2 | 97.9 | 250.8 | 127.3 / 135.3 | 219.6 / 267.5 | 1.058 / 1.604 |
| 2D | 300 | 213.3 | 79.9 | 194.7 | 67.7 / 14.9 | 198.9 / 211.1 | 0.096 / 0.122 |
| 3D | 1 | 0.012 | <0.02 | <0.02 | 356.8 / 356.8 | 172.8 / 172.8 | 2.093 / 2.091 |
| 3D | 20 | 22.8 | 18.0 | 14.0 | 397.3 / 404.0 | 175.7 / 170.7 | 1.193 / 1.709 |
| 3D | 80 | 172.7 | 147.9 | 88.0 | 299.0 / 424.4 | 208.6 / 152.3 | 1.332 / 0.629 |
| 3D | 150 | 296.9 | 264.9 | 126.6 | 134.0 / 367.6 | 214.8 / 155.2 | 0.832 / 0.633 |
| 3D | 300 | 344.3 | 290.6 | 180.2 | 98.8 / 296.6 | 219.2 / 173.9 | 0.023 / 0.129 |

Paired columns give recording / prediction. Each row averages three scene-level measurements with equal scene weights. Particle IDs receive equal mass. Gyration radius is RMS distance to the centroid. Centred RMSE subtracts each cloud’s own centroid before comparing matched IDs. It includes internal rearrangement. The [full table](drift.csv) gives per-axis spreads, mean velocity components, velocity errors and counts. Velocities use one 2.5 ms backward difference. Steps count from the second seed frame.

## End-of-run inactivity

| Scene | IDs | Centre y (mm), recorded / predicted | Static IDs, recorded / predicted | Estimated prefilter off | Passed prefilter but static | Fixed for last 20 steps above 5 cm |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| 2D 1 | 1,730 | 100.1 / 18.8 | 0 / 1,135 | 470 | 665 | 0 |
| 2D 11 | 1,241 | 63.8 / 12.4 | 4 / 1,229 | 834 | 395 | 3 |
| 2D 21 | 212 | 39.3 / 13.6 | 0 / 212 | 212 | 0 | 0 |
| 3D 1 | 11,145 | 83.5 / 510.3 | 213 / 10,040 | 9,645 | 395 | 9,820 |
| 3D 11 | 11,172 | 103.5 / 67.2 | 5 / 8,346 | 346 | 8,000 | 1,078 |
| 3D 21 | 8,982 | 109.5 / 312.4 | 0 / 8,875 | 8,758 | 117 | 8,756 |

Static means exact equality of saved positions over the last interval. The last column requires 21 identical consecutive positions over 50 ms. None of the six recordings contained such a streak above 5 cm. Height alone cannot establish whether a grain has support.

[Drift.py](Drift.py) reconstructs the final [prefilter](../../Train/Hybrid/Gate.hlsl) decision from the preceding two saved positions and the same wrapped eight-corner activity maximum as [Frozen.cpp](../Frozen.cpp). The binary retains unrounded step vectors internally, so this is an estimate. No estimate fell within 0.0001 encoded units of the cutoff. Every estimated rejection corresponded to an unchanged position. Static IDs that passed the prefilter can reflect the motion classifier or an update too small to change the saved float. Its internal logit was unavailable.

A possible failure mechanism is that quiet neighbourhoods cannot restart by themselves. When the entire neighbourhood falls below the 0.01159-unit cutoff, the prefilter clears recurrent state and skips inference. The learned free-motion component alone would contribute about 0.0090 encoded units from rest in 3D and 0.0170 in 2D. Neither component can run while the prefilter stays closed. This comparison does not establish what caused the first stall. The high count of static IDs passing the final prefilter in 3D scene 11 warrants a separate check of the motion classifier.

## Reproduce

Use Python and NumPy from the project root. The [original scorer](../../../09-EXAMM-6/Paper/evaluate.py) supplies the binary interface. Both test files, the executable and the frozen gate parameters are checked against their recorded digests. The script checks final static counts against the archived trajectory scores. At most two independent CPU predictions run concurrently.

```powershell
python -B Approaches/13-EXAMM-10/Paper/Diagnostics/Drift.py Checks/Examm10/Paper/Hybrid Checks/Examm6/paper-input Checks/Examm10/Diagnosis
```
