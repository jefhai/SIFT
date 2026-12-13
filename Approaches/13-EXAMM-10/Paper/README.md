# Sand at 400 Hz

All three EXAMM - 10 motion models ran 300 consecutive predictions on the same 30 two-dimensional and 100 three-dimensional public Sand test trajectories. Each model advances **2.5 ms per prediction**. This matches the reference cadence and removes the time mismatch in [EXAMM - 9](../../12-EXAMM-9/Paper/README.md).

**Hybrid had the lowest mean long-rollout error of the three.** It still had 2.59 times the published TRACE error in 2D and 2.32 times in 3D. None met our 30% reduction target. DEM-only was the most useful model for the full litter bed, which is a different problem.

[All results](Results/summary.csv) · [Matched differences](Results/paired.csv) · [Individual DEM cases](Results/DEM) · [Individual MPM cases](Results/MPM) · [Individual Hybrid cases](Results/Hybrid)

| Measurement | DEM | MPM | Hybrid | Published TRACE | Target |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2D mean rollout RMSE | 0.315895 | 0.244810 | 0.241877 | 0.0933 | 0.06531 |
| 2D mean final RMSE | 0.352282 | 0.294556 | 0.281006 | 0.1175 | |
| 2D mean 20-step RMSE | 0.012400 | 0.007813 | 0.007900 | 0.0042 | |
| 2D mean deposit error | 0.560567 | 0.495618 | 0.498353 | 0.0785 | |
| 3D mean rollout RMSE | 0.309693 | 0.243093 | 0.228974 | 0.0989 | 0.06923 |
| 3D mean final RMSE | 0.343474 | 0.301717 | 0.283874 | 0.1113 | |
| 3D median peak energy ratio | 1.118772 | 1.000174 | 0.999188 | 0.992 | 1.000 |

The published numbers come from [TRACE v2, Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2). We converted the printed position-error units by a factor of 0.01. Lower errors are better. The ideal peak ratio is one. We did not rerun the published network. SIFT's compact TRACE is a separate local GPU comparator.

![Position RMSE and kinetic energy over the 300 predicted positions](Results/Transfer.png)

## What changes with the training data?

Each comparison pairs trajectories by their original split index. [Summary.py](Summary.py) checks the original test hashes, particle counts and reference diagnostics. It draws 10,000 bootstrap samples of entire trajectories with replacement. Intervals describe variation across cases for these fixed models. They do not include training seed uncertainty.

- In 3D, Hybrid improved 64 of 100 cases over MPM. The average reduction was 0.01412, with a 95% paired interval of 0.00587 to 0.02240. That is a 5.81% reduction relative to MPM.
- In 2D, Hybrid improved 19 of 30 over MPM. The mean reduction was 0.00293, with a paired interval of −0.00807 to 0.01332. The data are consistent with a small advantage for either model.
- MPM had the best short-window error. Hybrid's full 2D rollout still ended with 0.2810 mean error. Errors accumulate even when the first few steps look plausible.
- Against version 9, Hybrid's mean rollout error decreased 14.18% in 2D and increased 18.99% in 3D. The time convention, training sources, graph, decoder and exchanges all changed. These numbers cannot identify a single cause.

## Where the model fails

None of the predicted centres left the box. Good peak energy and containment can coexist with an inaccurate deposit. In 3D the mean absolute deviation of the normalized energy curve was 0.385 for DEM, 0.104 for MPM and 0.080 for Hybrid. Yet 882,335 of the 996,690 Hybrid tracks had exactly equal float32 coordinates on the final two steps. For the reference, 30,588 did. The same counts were 30,319 for DEM and 794,748 for MPM. A zero change alone cannot distinguish a real resting contact from an incorrect stop.

[Selected trajectories and centre-of-mass diagnostics](Diagnostics/README.md) examine where the particles stopped. A separate [gate intervention](Activity.py) uses validation trajectories from the training prefixes. No ablation weights replace the scored exports.

### Why do so many grains stop?

We replayed the Hybrid model on ten 2D and three 3D validation trajectories from the training files, first as fitted and then with each stage of its activity decision bypassed in turn. The [full measurements](Results/activity.csv) use the same weights and starting conditions. Each row averages scenes equally. Static means that the final two stored positions were exactly equal.

| Hybrid activity decision | 2D static | 2D rollout RMSE | 3D static | 3D rollout RMSE |
| --- | ---: | ---: | ---: | ---: |
| Original | 89.21% | 0.245281 | 93.08% | 0.240373 |
| Bypass prefilter | 89.18% | 0.245277 | 93.08% | 0.240373 |
| Also bypass decoder gate | 0.03% | 0.244799 | 0.00% | 0.239902 |

The decoder's binary decision explains most exact stops in this check. Forcing motion reduced mean position error by only about 0.2% in each dimension. A grain can continue moving by a tiny amount and still fall far short of the reference. The next test should measure the velocity and travel of still-moving grains through impact and settling. These 13 cases cannot establish the behaviour of the separately calibrated litter model.

## Evaluation scope

The [official test reader](../../09-EXAMM-6/Paper/records.py) verifies all bytes, the nominal step and ordered particle counts. The [standalone prediction executable](Frozen.cpp) receives only two positions per point and the prediction horizon. It initializes history to zero. Each following observation uses its own predicted positions and displacements. The box always has stationary walls. In 2D the out-of-plane component is zero. Scoring reads truth separately.

The common [metric implementation](../../09-EXAMM-6/Paper/metrics.py) computes RMS Euclidean position error across points. Each scene gets equal weight. The long mean includes one shared zero-error starting position and 300 future frames. Restricting the average to the 300 predictions gives Hybrid 0.242684 and 0.229737. The short metric averages 15 windows of 20 future steps each with independent resets. The published treatment of seed frames may differ.

Different training sources are legitimate for evaluating complete systems on the same data. To isolate architecture, train both architectures on the same subsets, with matched compute and model-selection budgets. Here the Sand training data are a **subset** of the training split, and the three EXAMM networks selected different topologies. Hybrid stores additional conditional edge coefficients. The repeated use of this public benchmark during SIFT development also motivates a new blind confirmation set.

The Sand replay uses the original prefilter and learned motion head plus two learned edge passes. The large litter bed subsequently needed [a separately calibrated activation profile](../Train/README.md). Do not equate these trajectories with running the packaged DLL on Sand. Performance of the C++ scoring processes is excluded from the GPU speed comparisons. The recorded provenance includes the driver hash before the default Open selection changed from Hybrid to DEM. The scoring executable compiles the chosen arm directly and never calls Open.

## Reproduce

Use the [public test downloads](../../09-EXAMM-6/Paper/README.md) and a fresh output root on a Windows machine with LLVM-MinGW, NumPy and Pillow. Run from the repository root. The source tree includes the frozen weights.

~~~powershell
$paper = 'Approaches/13-EXAMM-10/Paper'
$work = 'Checks/Examm10/Paper'
$data = 'Checks/Examm6/paper-input'
foreach ($arm in 'DEM','MPM','Hybrid') {
    python -B "$paper/Run.py" --arm $arm --compiler clang++.exe --data $data --workers 4 --out "$work/$arm"
    if ($LASTEXITCODE) { throw "Sand evaluation failed for $arm" }
}
python -B "$paper/Summary.py" $work
python -B "$paper/Plot.py" $work
~~~

With [the training prefixes](../MPM/README.md) present, the post-fit intervention is `python -B "$paper/Activity.py" Checks/Examm10 clang++.exe`. It uses a fresh Activity scratch folder and writes the table in Results.
