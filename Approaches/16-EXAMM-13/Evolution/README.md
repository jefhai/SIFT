# EXAMM‑13 · Evolving a transport-sensitive recurrent core

## Population search

[Search.py](Search.py) reuses the [version 10 host](../../13-EXAMM-10/Evolution/Search.cpp) with an extra [fitness evaluator](Score.h) compiled into a temporary copy by [Build.py](Build.py). The upstream [EXACT implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) performs mutation, stochastic fitting and island selection. Each candidate's score is written to the genome before insertion. Three seeds use two islands of six, three mutations, four backpropagation iterations per candidate and 192 proposals each.

We use 108 training and 84 validation windows from the existing [DEM corpus](../../13-EXAMM-10/Data/README.md). Each window supplies 32 recorded observations of one grain. Half the draws prioritize rising surfaces, one sixth prioritize slow receivers and the remainder are sampled uniformly from unselected windows. A rising opportunity has vertical wall travel above 0.05 mm per step, surface normal y above 0.25 and start-centre gap to the next wall pose below 1 mm. Windows with at least one such step are eligible. [Indices and hashes](sources.json) give 582 training and 442 validation opportunities, plus 23 receiver steps in each split. Each seed uses identical selections. The held-out test split stays closed. The longer EXAMM‑13 fixtures are reserved for downstream work.

EXACT fits eight directional and activity targets from 20 features. During selection, the frozen EXAMM‑12 readout consumes each graph's input activations and outputs, uses its hard activity decision and reconstructs motion from the eight observed directions. The score before structural penalties is 0.18 times the [version 10 auxiliary objective](../../13-EXAMM-10/Evolution/README.md) plus mean vector error, 0.75 times the rising-subset vector error and 0.04 times absolute accumulated vertical error averaged over windows. Each motion component is measured in millimetres. Structural costs and eligibility checks remain those of version 10. The auxiliary objective uses recorded observations, and the readout precedes width scaling, scheduling and contact exchanges. GPU cost is absent from this population score. Full-bed trials are needed for deployment decisions.

| Seed | Winner | Eligible proposals | State words | Mean error mm | Rising error mm | Vertical drift mm | Score |
|---|---:|---:|---:|---:|---:|---:|---:|
| [13007](Node-13007/audit.json) | 167 | 84 | 4 | 0.09101 | 0.11555 | 1.01380 | 0.25233 |
| [13033](Node-13033/audit.json) | 110 | 93 | 3 | 0.08237 | 0.11199 | 1.38579 | 0.26430 |
| [13063](Node-13063/audit.json) | 175 | 92 | 1 | 0.08829 | 0.10702 | 1.29959 | 0.26287 |

The 576 proposals included 479 distinct active graph signatures and 181 distinct eligible signatures. Seed 13007 won the composite objective. Seed 13063 performed better on the rising subset. The selected [winner.json](winner.json) has 236 core parameters and four recurrent edges. [motion.json](motion.json) combines that initialization with the frozen EXAMM‑12 decoder and drift for downstream fitting. These are intermediate artifacts. [Independent replay](replay.csv) through the PyTorch model in double precision agreed with each winning motion score component to within 2.5 × 10⁻¹⁵ mm. Native topology output agreed with the stored float32 samples to within 3 × 10⁻⁸.

## Paired training controls

[Prefit.py](Prefit.py) uses the [EXAMM‑13 endpoint criterion](../Train/Core.py) and an explicit output-width transform during fitting. Every arm receives 480 AdamW updates of 384 windows, 128 of them sampled with replacement from the 18,372 training windows containing a rising opportunity. The others are sampled from all 179,200 training windows. Each arm uses the same random sequence and validation indices. The fixed topology starts from the already-trained EXAMM‑12 core, while the newly evolved core starts from the population winner. A four-state GRU with an eight-output projection starts with random recurrent weights and the same pretrained decoder. A fourth control resets the evolved graph's state at every step throughout training and validation. Initial training histories and parameter counts differ. One fit seed cannot establish a general architectural advantage.

The validation set contains 4,096 recorded windows. The lift subset here is narrower than the selection subset. It includes 1,144 upward horizontal lift steps specified by the common endpoint evaluator. The saved checkpoint minimizes the endpoint validation objective plus 0.35 times lift error and 0.10 times absolute vertical lift bias, checked every 80 updates. The figures below use the last update for an equal-budget comparison.

| Model | Mean step error at 1 mm | Lift error at 1 mm | Mean step error at 1.57 mm | Lift error at 1.57 mm |
|---|---:|---:|---:|---:|
| New EXAMM core | 0.06299 | 0.06866 | 0.05236 | 0.06567 |
| EXAMM‑12 topology refit | **0.05983** | **0.06426** | **0.04852** | **0.06013** |
| Four-state GRU | 0.06554 | 0.07365 | 0.05464 | 0.06780 |
| New core retrained with memory reset | 0.06261 | 0.06743 | 0.05197 | 0.06438 |

All errors are mean Euclidean displacement errors in millimetres per 2.5 ms interval. Width is the soft saturation scale. The existing topology refit performed best in these [paired recorded-window controls](Prefit/curves.csv). The new recurrent graph beat the small GRU but performed slightly worse than its own reset control. This experiment supplies no evidence of a gain from recurrent history in the new core. The 1.57 mm refit was saved at update 400 because it had a better composite score. The other three [warm starts](Prefit) use update 480. These checks omit branching, state expiry, spatial exchange and autonomous evolution of the bed.

## Reproduction

Use the Windows EXACT libraries produced by the [fitness build](../../03-EXAMM/ContactLab/fitness/Build.ps1) and the [version 10 training and validation windows](../../13-EXAMM-10/Evolution/README.md). Supply a fresh scratch directory. C++ uses LLVM‑MinGW. Python needs NumPy and CPU PyTorch. From the SIFT root, update the following paths to your generated inputs.

```powershell
$e = 'Approaches/16-EXAMM-13/Evolution'
$v10 = 'Checks/Examm10'
$samples = "$v10/Evolution/Samples"
$out = 'Checks/Evolution13-Reproduction'
python -B "$e/Build.py" clang++.exe Checks/FitnessBuild "$out/Bin"
python -B "$e/Search.py" "$out/Bin/Transport.exe" $samples "$out/Search"
python -B "$e/Verify.py" "$out/Search/Winners" $samples
python -B "$e/Prefit.py" $v10 "$out/Prefit"
python -B "$e/Prefit.py" $v10 "$out/Prefit157" --width 1.57
python -B "$e/Archive.py" "$out/Models" "$out/Prefit" "$out/Prefit157"
```

Prefit uses the archived population winner by default so a rerun can reproduce the fitting experiment independently of the search. Pass `--initial` with the path to a new search's `Winners/motion.json` to fit that result instead. Score validation is independent of the solver shaders. Floating-point results may vary with compiler and CPU.
