# Sand training-prefix calibration

[Estimate.py](Estimate.py) reads only complete SequenceExamples from two local training TFRecord prefixes. No benchmark test file is an input. The two raw prefixes stay outside the repository. No trajectory is used to fit the moving-surface model here.

| Sample | Complete trajectories used | Downward acceleration, median | Initial nearest spacing, median | Spacing 10th–90th percentile |
|---|---:|---:|---:|---:|
| Sand 2D | 4 | 9.80377 m/s² | 7.09969 mm | 6.72677–8.01938 mm |
| Sand-3D | 3 | 9.81331 m/s² | 13.60611 mm | 13.14489–14.67114 mm |

For each trajectory, keep the first seven frames. To reduce support effects, omit particles whose vertical coordinate falls within the bottom fifth of the initial occupied height. The acceleration estimate pools −(y(t+2) − 2y(t+1) + y(t)) / Δt² over the retained points. It assumes meters, y up and Δt = 0.0025 s. This height screen does not guarantee free flight. One of the three 3D trajectories had a much wider acceleration distribution with median 12.19 m/s². The other two had medians near 9.81 m/s².

At frame zero, take up to 1,024 particle IDs evenly spaced through the record. Find the nearest other point among **all** particles for each selected ID. The reported values pool those distances across records. These measurements characterize sample spacing. Half that spacing is a possible proxy for sphere radius in a numerical comparison. It does not establish physical grain size.

Run with Python and NumPy, supplying a folder containing `Sand-train-part.tfrecord` and `Sand-3D-train-part.tfrecord`. The observed prefixes were 16 MiB and 160 MiB. The small parser understands length-delimited position arrays in these SequenceExamples, skips incomplete trailing records and does not validate CRC checksums.

```powershell
python -B Estimate.py PATH_TO_PREFIXES --dt 0.0025
```
