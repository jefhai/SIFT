# EXAMM - 7 · Sand scaling and interpenetration

[Figure 13](Figure13.svg) follows [TRACE v2 §3.5.2](https://arxiv.org/html/2609.02991v2#S3.F13). [Figure 16](Figure16.svg) follows the [full rollout comparison in §4](https://arxiv.org/html/2609.02991v2#S4.F16). Both use the [discrete CPU transfer](../../../Approaches/10-EXAMM-7/Paper/README.md). The Unity litter scenes and scoop timings are separate experiments.

## Scaling with scene size

Across all 100 3D test scenes, mean rollout RMSE and particle count have a Pearson correlation of 0.358. By the final step the median ratio of predicted to reference pair counts reaches **3.471**. The graph solver brings many more particles within the counting radius than appear in the material point method (MPM) reference.

| Rollout step | 1 | 60 | 150 | 225 | 299 |
|---|---:|---:|---:|---:|---:|
| EXAMM - 7 pairs per particle | 7.34 | 25.27 | 31.75 | 29.97 | 25.11 |
| MPM pairs per particle | 7.36 | 6.55 | 7.04 | 7.12 | 7.13 |

We inferred the five indices from the marker positions in [the original chart](https://arxiv.org/html/2609.02991v2/figures/013-3d-scaling-scene-size.png). Step zero is the second seed frame. Panel D uses step 300. The [contact audit](contacts.csv) also retains steps 0, 75 and 300 for comparison with the [earlier harness](../../../Approaches/09-EXAMM-6/Paper/README.md).

For this diagnostic we count unordered particle pairs with centre distance strictly below 0.025. We exclude walls and self-edges. Panel B divides by the scene particle count and then takes the median across scenes. This is half the mean degree. These pairs are reconstructed from positions after simulation. The EXAMM solver uses a different internal graph with candidate contacts from two instants. Its memory allocation cannot be inferred from this chart.

Mean process time per predicted step was **15.13 ms** on an AMD Ryzen 7 9800X3D, with a fitted slope of 1.925 ms per thousand particles and Pearson r of 0.892. Each point represents the entire 300-step process time divided by 300. Six workers ran independent scenes concurrently. Startup, file I/O and scheduling affect the measured times. Reading the test object, error scoring, diagnostic scans and chart generation are excluded. Comparing this number to a GPU timer would not establish a speedup.

## Full rollout comparison

| Test | Learned mean overlap | Uniform mean overlap | Learned median RMSE | Uniform median RMSE | TRACE median RMSE |
|---|---:|---:|---:|---:|---:|
| 2D · 30 scenes | 20.76% | 25.99% | 0.1635 | 0.1934 | 0.0784 |
| 3D · 100 scenes | 17.31% | 18.21% | 0.1764 | 0.1826 | 0.0875 |

Both EXAMM variants share the recurrent contact decoder, acceleration and wall models. Uniform weighting retains the degree cap. The learned weights reduce mean overlap but leave considerable interpenetration. These are simulated spheres with assigned radii. The MPM inputs supply material points without physical radii.

Panel B uses the rounded per-scene rollout errors in TRACE [Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2#A1.T3), divided by 100 to undo the table scale. Rounding can shift the last digit of the reported median. Each box spans the 25th through 75th percentiles with a median line and minimum-to-maximum whiskers. The original GNS and NMGNS baselines were omitted. Panels A and C show the measured EXAMM variants only because we have no matched TRACE per-step series. The paper's multi-seed aggregate scores are separate from these individual rollouts.

For each predicted frame, the [spatial scan](Scan.cpp) visits each unordered pair once. Where the distance is less than the assigned diameter, overlap is 100 times one minus distance divided by diameter. The diameters are 0.0072 in 2D and 0.0136 in 3D. We average across intersecting pairs, then equally across scenes. A scene with no overlaps contributes zero. This occurred in 12 of the 9,000 learned 2D scene-steps. The table averages over steps 1 through 300. The trajectory RMSE means include the zero-error seed, as in the shared evaluator.

## Evidence and reproduction

[All scene measurements](scenes.csv) · [Curves and pair counts](curves.csv) · [Per-step Graph RMSE for all 3D scenes](Graph-3-rmse.csv) · [Sampled 3D contacts](contacts.csv)

Run from the Sift root in Windows PowerShell with LLVM-MinGW, Python 3, NumPy and about 12 GB of scratch space. First [obtain the verified test objects](../../../Approaches/09-EXAMM-6/Paper/README.md). Place the HTML of [TRACE v2](https://arxiv.org/html/2609.02991v2) at `Checks/trace-v2.html`. Our copy had SHA-256 `6A3E4BD72575699DDCD2824B44830F183B2920F06E15E03D3FF9A847164104B1`. Choose a fresh scratch path.

```powershell
$dir = 'Documentation/Media/Scaling'
$run = 'Checks/Scaling'
$src = 'Approaches/10-EXAMM-7/Paper/Graph.cpp'
New-Item -ItemType Directory $run
clang++.exe -std=c++20 -O3 -static '-Wl,--threads=1' $src -o "$run/Graph.exe"
clang++.exe -std=c++20 -O3 -static '-Wl,--threads=1' -DUNIFORM_MESSAGES $src -o "$run/Uniform.exe"
clang++.exe -std=c++20 -O3 -ffp-contract=off -static '-Wl,--threads=1' "$dir/Scan.cpp" -o "$run/Scan.exe"
& "$run/Scan.exe"
python -B "$dir/Replay.py" --exe $run --data Checks/Examm6/paper-input --scratch $run --workers 6
python -B "$dir/Analyze.py" --scan "$run/Scan.exe" --paper Checks/trace-v2.html --scratch $run --workers 6
python -B "$dir/Figures.py"
```

The first two Python programs rewrite the evidence files. [Replay.py](Replay.py) verifies scene order, input hashes and each trajectory's mean and final RMSE against the archived scores. The two executables used here matched the archived hashes. [Analyze.py](Analyze.py) checks appendix particle counts and compares five reference graph snapshots per scene with the earlier measurements. Its tolerance of two edges permits differences in floating-point precision. The scanner self-test compares both dimensionalities and all three cutoffs against direct enumeration. [Figures.py](Figures.py) alone regenerates the SVGs from the saved CSVs.
