# EXAMM - 7 on the published Sand tasks

[Graph.cpp](Graph.cpp) evaluates a frozen discrete grain solver on the held-out 2D and 3D Sand trajectories. The [TRACE paper](https://arxiv.org/html/2609.02991v2) and the [existing test harness](../../09-EXAMM-6/Paper/README.md) define the position, energy and deposit measurements. The reference trajectories come from a material point method. The executable uses no continuum grid dynamics. Each input particle keeps its identity throughout a rollout.

The [interactive comparison](../Results/Sand/Report.html) uses the shared pair, wall, acceleration and context models. The simulator also has a later displacement fit for isolated free flight. These CPU executables retain their original position integration and reference particle mass. They do not replay the D3D11 program or time a TRACE checkpoint.

## Reproduce

Use PowerShell at the project root with LLVM MinGW, Python and NumPy. Follow the [test data instructions](../../09-EXAMM-6/Paper/README.md) first. The compiler requires C++20. The output directories for each evaluation must be new.

```powershell
$src = 'Approaches/10-EXAMM-7/Paper/Graph.cpp'
$tests = 'Approaches/09-EXAMM-6/Paper'
$data = 'Checks/Examm6/paper-input'
$out = 'Checks/Examm7/paper'
New-Item -ItemType Directory -Force -Path $out
clang++.exe -std=c++20 -O3 -static '-Wl,--threads=1' $src -o "$out/Graph.exe"
clang++.exe -std=c++20 -O3 -static '-Wl,--threads=1' -DUNIFORM_MESSAGES $src -o "$out/Uniform.exe"
foreach ($model in 'Graph','Uniform') {
    $exe = "$out/$model.exe"
    python -B "$tests/evaluate.py" --data $data --dim 2 --exe $exe --out "$out/$model-2"
    python -B "$tests/evaluate.py" --data $data --dim 2 --short --exe $exe --out "$out/$model-2-short"
    python -B "$tests/evaluate.py" --data $data --dim 3 --exe $exe --out "$out/$model-3"
    python -B "$tests/compare.py" "$out/$model-2" "$out/$model-2-short" "$out/$model-3" --out "$out/$model.json"
}
```

To run all nine evaluations including the adapted model and generate a new offline report, use a new output directory.

```powershell
./Approaches/10-EXAMM-7/Paper/Run.ps1 -Compiler clang++.exe -Python python.exe -Data $data -Output Checks/Sand7 -Workers 8
python -B ./Approaches/10-EXAMM-7/Paper/Report.py --root Checks/Sand7 --out Checks/Sand7/Report.html
```

Set `--workers N` on the evaluator for independent CPU processes across scenes. The process times include startup and file I/O. They cannot establish a GPU speedup.

## Model and checks

- Each process receives two frames only. The first velocity is their difference divided by 0.0025 seconds. The first output state repeats frame 1. The long protocol then predicts 300 steps. The short protocol starts a new process for every 20 predictions, resetting both particle and wall memory.
- The translated boxes have width 0.8 in 2D and 0.6 in 3D. The graph uses the paper's assigned radii of 0.0036 and 0.0068. Actual MPM particle radii are unavailable. The contact model maps these radii to a 1 mm reference sphere. Lengths scale by the radius ratio and both velocities and step duration by its square root. This preserves gravitational similarity. The sphere density of 1600 kg/m³, stiffness inputs of 220 and 121 N/m, damping ratios of 0.15 and 0.065 and friction descriptor of 0.55 are transfer assumptions.
- Two spatial hashes detect pairs touching at the start or at the predicted endpoint. [Pair.h](../Evolution/Pair.h) evaluates one response per unordered pair. The previous hidden state belongs to those two exact particle IDs and expires after separation. [Context.h](../Context.h) weights each message and aggregates incident weights. Both particles receive the same gain and opposite impulses. The uniform control replaces each weight by one and uses the smaller of one and 2.45 divided by degree. It retains the evolved pair network, learned body acceleration and wall model.
- [Model.hlsl](../External/Model.hlsl) supplies the body acceleration and per-face wall response. Wall memory is indexed by particle and face. The solver bounds isolated impulses against elastic rebound and friction, then limits simultaneous particle impulses to prevent an increase in total translational kinetic energy from that update. Two positional correction sweeps separate active pairs. The walls constrain positions and remove remaining inward normal velocity.
- The CPU transfer omits particle spin and uses translational slip. The endpoint checks can miss crossings between samples. Projection can change potential energy and the displacements used in finite-difference energy measurements. The contact work bound alone does not guarantee energy conservation or eliminate all overlap.

## Separate Sand adaptation

[Adapted.cpp](Adapted.cpp) keeps the frozen recurrent impulse decoder, learned message aggregation, wall response and acceleration. A four-parameter readout controls the range of neighboring particles, the strength of pair and wall responses, and how much of each particle's velocity comes from its constrained displacement. Pair influence falls linearly to zero between one diameter and the fitted cutoff. The adapted solver projects overlapping positions four times per tick. The original solver uses two sweeps. This experiment changes both the graph and the integration method.

[Fit.py](Fit.py) selects among nine parameter combinations separately in each dimension. It minimizes mean rollout RMSE plus 0.3 times final RMSE, 0.08 times normalized energy curve MAE, and 0.03 times the absolute deviation of peak energy ratio from one. Both searches selected a 1.14 diameter cutoff, 0.90 pair gain, 0.65 constrained velocity fraction and 1.0 wall gain. The exported [Fitted.h](Fitted.h) is compiled directly into the prediction executable. [fit.json](fit.json) stores every candidate, prefix digest and check result.

Only the leading records of the original DeepMind **training** files entered this search. The first seven 2D scenes and first two 3D scenes selected the readout. The remaining three 2D scenes and one 3D scene were reserved to check transfer. The official test set supplied no fitting examples. The check is too small for a generalization claim.

| Reserved training scenes | Original | Adapted |
| --- | ---: | ---: |
| 2D mean rollout RMSE | 0.12651 | 0.15305 |
| 2D mean deposit error | 0.50367 | 0.15955 |
| 3D rollout RMSE | 0.26735 | 0.19840 |
| 3D peak energy ratio | 1.48695 | 1.01223 |

The adapted model reduced the 3D trajectory and energy errors. It also improved 2D deposit geometry, while 2D particle trajectories became less accurate. The control is the complete original graph solver.

Build the frozen model with the same evaluation CLI used above. To reproduce the fit, place the first 16,777,216 bytes of Sand and 167,772,160 bytes of Sand-3D from the [original training datasets](https://github.com/google-deepmind/deepmind-research/tree/master/learning_to_simulate) in `$data` under `Sand-train-part.tfrecord` and `Sand-3D-train-part.tfrecord`. Use the earlier PowerShell variables and the original Graph executable. The fitter uses at most seven CPU jobs and writes a fresh header in the output folder.

```powershell
$dir = Split-Path $src
clang++.exe -std=c++20 -O3 -static '-Wl,--threads=1' "$dir/Adapted.cpp" -o "$out/Adapted.exe"
clang++.exe -std=c++20 -O3 -static '-Wl,--threads=1' -DFIT_READOUT "$dir/Adapted.cpp" -o "$out/Fit.exe"
python -B "$dir/Fit.py" --data $data --fit "$out/Fit.exe" --original "$out/Graph.exe" --out "$out/search"
```
