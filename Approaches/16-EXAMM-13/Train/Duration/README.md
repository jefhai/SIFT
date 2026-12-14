# Does a longer EXAMM-13 fit improve position error?

**A threefold increase in updates reduced position RMSE by 0.73% on the litter validation set.** The change was small and varied by scene. This experiment measures the final supported-motion fit. It does not measure a full retraining of the inherited network or a new result on the [Sand benchmark](../../Table5/README.md). The player still uses the 144-update checkpoint.

[Training trace](fit.csv) · [Paired validation cases](Validation.csv) · [Extended motion weights](motion.json) · [Extended activation](transport.json) · [Original fit](../README.md)

## Controlled extension

The [trainer](../Rollout.py) uses the original seed 13001 and the same EXAMM-12 initialization, network, activation, two contact exchanges, AdamW rates, data and sampling schedule. The first 108 updates use short windows followed by 32-step windows, with a 128-step rollout every 48 updates. The new `--extend-144` flag keeps the change of window length fixed when extending training. The seven recorded checkpoints through update 144 exactly reproduced the original validation metrics. The initial run and the extension both reached their lowest recorded validation loss at their last update. The extension’s optimization loop took about 112 seconds on the CPU. That time excludes data generation, earlier fits and architecture search.

Only 256 training cases update weights. Every 24 updates, 16 fixed validation windows of 12 steps provide the composite objective. A separate replay compares both checkpoints on **all 64 validation cases** over 64 steps spanning the support stopping event. Each case has 144 rotating DEM reference grains. We compute the square root of the mean squared Euclidean position error over all 64 steps and grain IDs for each case, then average over cases. No test split is opened by these two commands.

| Metric ↓ | 144 updates | 432 updates |
|---|---:|---:|
| Fixed-window validation loss | 0.654076 | 0.643851 |
| Mean 64-step position RMSE | 5.47393 mm | 5.43390 mm |
| Mean position RMSE at stop | 4.86872 mm | 4.82795 mm |
| Mean position RMSE at last step | 8.81298 mm | 8.73604 mm |

41 of 64 cases improved. Averaging each quartet sharing a seed, 10 of 16 groups improved. Resampling those groups as paired units gave a descriptive 95% interval of **−0.15% to +1.80%** for the reduction. It includes zero. This is one initialization, and the validation cases also contribute to checkpoint selection. The result provides limited evidence of a small gain on supported motion. It cannot predict a day-long fit or the accuracy of the full GPU solver.

## How to test the Sand question

[TRACE Appendix A and Table A.2](https://arxiv.org/html/2609.02991v2#A1.T2) describe 1,000 training trajectories per dimension. The authors use normalized acceleration targets over 15-frame windows followed by rollout fine-tuning with up to 150 drift steps and 12 supervised steps. They report about a day per model on one RTX 4090 in 2D and four in 3D. Time alone does not equalize training examples, architecture or compute.

A useful comparison would keep this frozen baseline, fit separate 2D and 3D EXAMM candidates on the public training splits, and measure several update budgets under multiple seeds. Compare the current objective with longer rollout training at equal budgets. Use the validation splits to select checkpoints by 300-step RMSE, overlap and energy drift. Freeze the recipe before reporting test results. Record processed particle-steps, GPU-hours, warmed inference time and memory for each candidate. Evaluate the original litter controls separately to detect lost capabilities.

## Reproduction

From `Approaches/16-EXAMM-13`, first generate the [data](../../Data/README.md) outside the source tree. Use an empty output directory and the [original training dependencies](../README.md).

~~~powershell
$base = '../15-EXAMM-12/Train/motion.json'
python.exe -B Train/Rollout.py D:/SiftData $base D:/LongFit 13001 432 middle --extend-144
python.exe -B Train/Rollout.py D:/SiftData $base D:/LongFit 13001 432 middle --validate-extension D:/LongFit
~~~

To reproduce the paired interval from this folder, use NumPy with the checked-in CSV.

~~~python
import csv
import numpy as np

with open("Validation.csv", newline="") as source:
    rows = list(csv.DictReader(source))
assert [r["folder"] for r in rows[:64]] == [r["folder"] for r in rows[64:]]
errors = np.array([float(r["rmse_mm"]) for r in rows]).reshape(2, 16, 4).mean(2)
groups = np.random.default_rng(13001).integers(0, 16, (10000, 16))
base, extended = errors[:, groups].mean(2)
print(np.quantile(100 * (1 - extended / base), [0.025, 0.975]))
~~~
