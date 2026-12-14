# Training and pruning the EXAMM‑15 cell in TRACE

[Cell and motion measurements](Results/Pruned/results.csv) · [Recorded CPU samples](Results/Pruned/latency.json) · [Original GRU profile](Results/Pruned/edge-share.json) · [Experiment setup](Reproduce.md)

[TraceExamm.py](TraceExamm.py) loads the released Sand simulator and replaces its internal edge GRU. The spatial attention, pair identities, birth network, processor, force decoder and constraints remain those of the original TRACE model. The executable model contains zero GRU modules. Every prediction in the saved runs calls the replacement once per frame, over all active pairs. The memory readout remains 16 values per edge. These are offline Sand checkpoints.

## What changed

We continued training the original [full-width EXAMM cells](Results/Full) on the same 32-step MPM contact histories. "Width" below counts **projected input features** out of the 256 incoming values. Every tested cell still carries 16 codes and three delayed values. Pruning reduces projection and recurrent work. It leaves per-edge storage unchanged at 19 values.

* **Training** uses [TrainPruned.py](TrainPruned.py) with 512 fit histories per dimension and 256 separate training-split histories for selection. The objective combines the original memory loss with 0.20 times smooth L1 on normal and tangential decoder outputs standardized by fit-set variability. Those force targets come from the frozen TRACE model. The MPM files provide observed particle motion. They contain no force measurements.
* **Greedy pruning** runs 600 Adam updates on the intact 12-feature model, ranks removals by their measured effect on 128 fit histories, and deletes one feature at a time. Each cut physically removes input projection columns, biases, graph nodes and incident connections. The model receives 600 recovery updates at widths 8 and 4. Delayed-source features are protected. Each stage restores its best selection checkpoint.
* **Exhaustive screening** starts from the same retrained 12-feature model. [Sweep.py](Sweep.py) scores all 2,048 subsets per dimension that retain the one required delayed input. All masks see the same 32 training histories. Each width’s lowest-scoring mask is checked against a rebuilt smaller graph. [2D masks](Results/Sweep/D2/masks.csv) and [3D masks](Results/Sweep/D3/masks.csv) identify the retained channels by the set bits of a 12-bit integer. The screening is exhaustive for this input subset space only.
* **Shortlist** training gives the two best masks at each of widths 4, 6 and 8 another 160 updates each. The lowest selection loss earns a further 600 updates. There are 12 retrained finalists across both dimensions. The search never sees the audit split or a complete forecast. The [2D log](Results/Sweep/D2/sweep.json) and [3D log](Results/Sweep/D3/sweep.json) include retained inputs, selection curves and winning masks.
* **Inference** uses [FastCell.py](FastCell.py) to pack fixed weights and state indices once. [Measure.py](Measure.py) requires exact equality against the unpacked cell for all 32 updates on the audit histories. Its CPU test rotates invocation order, warms up each cell ten times and records 40 samples of 8,192 updates. Timings include input projection, state update and readout. They exclude graph building, attention, birth and the rest of the simulator.

## Observations

**The four-input cell had the lowest position error in this pruning study.** The eight-input finalists selected by the broader search matched teacher memory better and predicted particle motion less accurately. All retained cells are available for replay. The original [Sand pilot](README.md) remains the reference for older variants.

| Cell inside TRACE | 2D position RMSE | 3D position RMSE | 3D coefficients | 3D cell time |
|---|---:|---:|---:|---:|
| Retrained, 12 inputs | 0.02639 | 0.02241 | 4,204 | 1.325 ms |
| Pruned, 8 inputs | 0.02141 | 0.01891 | 3,099 | 1.325 ms |
| Pruned, 4 inputs | **0.01662** | **0.01642** | **1,996** | **1.233 ms** |
| Search finalist, 8 inputs | 0.02446 | 0.01907 | 3,099 | 1.328 ms |

The four-input 3D cell used 52.5% fewer coefficients than its 12-input parent. It took 5.3% less CPU time than the released edge GRU for the isolated update and readout, with 16.7% higher 3D position error than TRACE’s 0.01407. That accuracy gap remains unresolved. The next experiment should rank finalists by predicted particle motion on additional training-split scenes before opening new validation cases.

Position error is the mean framewise particle RMSE over predictions from one validation case per dimension. The 2D case has 273 particles and 64 forecasts. The 3D case has 7,244 particles and 32 forecasts. We reused the development cases, so these results cannot establish generalization.

[ProfileEdge.py](ProfileEdge.py) measured the original GRU inside the full CPU simulator. Across two warmed rollouts per dimension the GRU occupied about 1.38% of 2D frame time and 1.09% of 3D frame time. Removing all its compute at unchanged workload would save only that fraction on this setup. A cell benchmark cannot establish an end-to-end GPU speedup over MPM. The [paper’s Table 5](https://arxiv.org/html/2609.02991v2) uses an RTX 4090. An equivalent GPU profile and matched full-scale tests remain open.

## Replay a single integrated model

Use the paths and verified inputs in [Reproduce.md](Reproduce.md). The first command needs the frozen author checkpoint, the archived EXAMM cell and one corresponding Sand scene. It uses no training loader or baseline forecast.

~~~powershell
python.exe -B "$code/TraceExamm.py" $ref $data "$work/Replay4" --dim 3 --variant Pruned/Width4 --packed
~~~

The output directory contains `forecast.npz` with one seed position frame followed by predictions, per-step error and edge counts. The `run.json` record identifies the model, GRU count and EXAMM calls. For other cells use `Pruned/Width12`, `Pruned/Width8`, `Sweep`, `Full`, `Distilled` or `Motion`.

## Repeat the search

Use a fresh work folder and the prepared pair dataset from [Reproduce.md](Reproduce.md). No external EXAMM build is needed to retrain the archived topology.

~~~powershell
python.exe -B "$code/TrainPruned.py" $ref $pairs "$work/Pruned"
python.exe -B "$code/Sweep.py" $ref $pairs "$work/Pruned" "$work/Sweep"
python.exe -B "$code/ProfileEdge.py" $ref $data "$work/edge-share.json"
python.exe -B "$code/Measure.py" $ref $pairs $work "$work/latency.json"
foreach ($variant in 'Pruned/Width12','Pruned/Width8','Pruned/Width4','Sweep') {
    $key = Split-Path -Leaf $variant
    foreach ($d in 2,3) {
        python.exe -B "$code/TraceExamm.py" $ref $data "$work/Replayed/$key/D$d" --results $work --dim $d --variant $variant --packed
    }
}
python.exe -B "$code/PackagePruning.py" $work "$work/PruningArchive"
~~~
