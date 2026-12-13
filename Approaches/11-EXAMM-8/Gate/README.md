# Per-grain activity classifier

[Extraction](Extract.cpp) · [Training](Fit.py) · [Frozen shader](Gate.hlsl) · [Validation sweep](gate.json) · [CPU export check](validation.csv)

Every grain runs this classifier before the larger motion network. The [runtime](../Contacts.hlsl) leaves an inactive grain in place and clears its displacement and recurrent state. An active result permits inference. It does not guarantee that the grain moves.

## Observations and fit

Use the six training and two validation trajectories from [the dense teacher](../Teacher/Inputs) at 120 Hz. A row must be valid at the current and next frame, and at the previous frame if available. The target is whether the next displacement exceeds **0.04 mm**. The input has four quantities, all in millimetres.

- Own displacement length over the preceding interval, zero at startup.
- Maximum preceding displacement among all grains in the same and 26 neighbouring 4 mm cells, including the grain itself. Each grain writes a maximum to eight cell corners and reads back the largest of those corners. Observed context includes the surrounding crop margin.
- Signed gap from the current centre to the nearest floor or box at the next prescribed pose, minus radius and clipped to [−4, 4].
- Length of motion of that surface point, using the [motion model's pose transform](../Train/Window.cpp). The floor has zero travel. The caller also supplies zero travel when the gap is at least 4 mm.

The CPU PyTorch fit draws 120,000 rows per training trajectory without replacement. It duplicates 25,735 rows with nonzero wall travel and masks their prior grain motion to zero. This input dropout trains the classifier to respond to an entering tool even when both motion histories are absent. Duplicates are excluded from all reported observation counts.

Five positive logistic coefficients weight smooth motion ratios and two gap-dependent wall terms. The 0.04 and 1 mm scales in the ratios are continuous normalizers. CPU Adam runs 30 epochs with a threefold positive-class weight. Validation replaces the training intercept by selecting a score cutoff. For each candidate recall target, take the highest cutoff compatible with the target on both paths. Select the strictest target from the recorded sweep that activates fewer than half the valid rows in each crop. All motion terms vanish at rest, and the selected cutoff is positive. No contact rules are applied inside the classifier.

## Validation only

The direct C++ evaluation of the exported shader produced the following results. The two paths were used to choose the operating point. No test case entered training, selection or this check.

| Path | Valid rows | Positive | Missed | Recall | Active | Precision |
|---|---:|---:|---:|---:|---:|---:|
| 007 CrossPush | 5,757,370 | 443,723 | 88 | 99.9802% | 43.13% | 17.87% |
| 008 PivotSlats | 5,776,861 | 444,583 | 83 | 99.9813% | 47.44% | 16.22% |

The classifier retained all 177,860 transitions from a displacement above 0.04 mm to one at or below it. These include slowing and stopping, with no explicit landing label. The largest missed displacement was 0.2554 mm or less. On 33 positive rows the grain, its neighbours and the nearest surface all had zero observed travel. The model cannot anticipate those events while keeping identical quiet inputs inactive.

[Check.cpp](Check.cpp) also sweeps 8,193 quiet gaps and verifies activation at 0.01 mm of wall travel for every in-band gap. Validation uses recorded histories inside dense crops. In a rollout, errors can change the next activity decision. These fractions do not measure whole-bed execution time or the end-to-end motion error.

## Reproduce

From the Sift root use the raw teacher captures under the indicated scratch directory, LLVM-MinGW, Python, NumPy and CPU PyTorch. The recorded version is in [gate.json](gate.json). Running the fit regenerates the shader and selection record in this folder.

```powershell
$src = 'Approaches/11-EXAMM-8/Gate'
$root = 'Checks/Examm8'
$out = "$root/Gate"
New-Item -ItemType Directory -Force $out | Out-Null
clang++.exe -std=c++20 -O3 -ffp-contract=off -shared -static "$src/Extract.cpp" -o "$out/Extract.dll"
python -B "$src/Extract.py" $root
python -B "$src/Fit.py" $root
clang++.exe -std=c++20 -O2 -ffp-contract=off -static "$src/Check.cpp" -o "$out/Check.exe"
& "$out/Check.exe" "$out/007-CrossPush-valid.npy" "$out/008-PivotSlats-valid.npy"
if ($LASTEXITCODE -ne 0) { throw 'Activity validation failed' }
```
