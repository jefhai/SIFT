# EXAMM - 8 · Recurrent node topology search

[Topology and initial weights](winner.json) · [Parity sample](parity.bin) · [Search implementation](Search.cpp) · [Checkpoint reader](Graph.h) · [Input provenance](Winners/sources.json) · [Verification](Verify.py)

## Frozen result

Seed **8923**, proposal **84**, had the lowest size-penalized validation error. The exported network has 20 observed inputs, two hidden tanh nodes and eight auxiliary outputs. Its 238 active parameters comprise 30 biases, 206 direct weights and two delayed weights. Each simulated node needs only two previous activations. A hidden self-loop carries recurrent state. The second delayed edge reads the previous transformed wall-gap feature. Both routes were active when this checkpoint was saved.

The saved weights initialize the [fine-tuning model](../Train/Model.py). They were selected for predicting auxiliary labels in eight-step sequences. Long-term trajectory quality, contact stability and full-scene performance require separate evaluations of the complete tuned model.

| Search seed | Selected ID | Eligible / proposed | Hidden nodes | Lag values | Validation MSE | Reset each step |
|---|---:|---:|---:|---:|---:|---:|
| 8101 | 110 | 74 / 120 | 1 | 4 | 0.044257 | 0.044301 |
| 8543 | 84 | 61 / 120 | 2 | 4 | 0.045232 | 0.045630 |
| 8923 | 84 | 89 / 120 | 2 | 2 | 0.042733 | 0.042718 |

The selected checkpoint scored slightly better with fresh state every step. Its auxiliary validation error provides no evidence that memory helps at this stage. The reset control uses the same weights and turns off every delayed edge. It leaves all immediate connections intact.

## Data and targets

[Samples.py](../Train/Samples.py) generates raw little-endian float32 tensors in C order with shape `[windows, 8, 28]`. Each row has twenty observations and eight targets. The first seven targets describe projected future displacement in observed basis directions. The last is +0.8 for displacement above 0.04 mm and −0.8 otherwise. The [feature encoder](../Features.h) defines the observation and basis order.

The upstream generator supplied 1,024 training windows and 384 validation windows. We used 256 and 192 respectively, selected at evenly spaced indices in each randomized file. The search reads no test scenes. The [source index](Winners/sources.json) records full and selected tensor hashes and all selected indices. The tiny schema CSV names EXACT's fields. Each training call receives the full selected binary sequences.

## How the topology was selected

[Train.py](Train.py) runs the pinned [EXACT implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) using the [fitness build](../../03-EXAMM/ContactLab/fitness/Build.ps1). Each run has two islands of six, one CPU worker, 120 proposals, a three-mutation setting and eight stochastic backpropagation iterations per candidate. Node types are limited to simple tanh to make every evolved operation portable.

The initial topology connects all inputs to the outputs, plus a fully connected one-node hidden route with a delayed self-loop. This supplies a working recurrent path at initialization. EXAMM can change its links, hidden nodes and weights. The selected graph acquired a second hidden node, changed its active direct links and acquired a second delayed source. Recurrence was a search constraint from the start.

Only models with one to three active hidden nodes, one to four lag sources, at most three direct edges along a path and an active feedback cycle qualify. The cycle check requires a one-step delayed edge whose destination reaches its own source through zero or more direct links. A lagged feature alone fails this test.

For each proposal, the independent C++ evaluator checks the frozen weights against EXACT's native validation loss within 1e−7. EXACT sums the eight target losses. The reported MSE averages over windows, timesteps and all eight channels. The ranking cost is

```text
MSE × (1 + 0.012 × lag_values + 0.004 × hidden_nodes + 0.00005 × parameters)
  + 0.000001 × lag_values
```

Ineligible proposals receive a large penalty, allowing partially useful topologies to evolve while excluding them from final selection. This score governs population insertion and final ranking. The cost terms approximate device storage and arithmetic. The search used no hardware timing. Each seed folder preserves all proposal scores, the winning native checkpoint, JSON export, parity rows and SHA-256 checks.

## JSON and portability

All indices are zero-based. The `nodes` array is topologically ordered. Node `id` is an innovation identifier. Edge `src` and `dst` refer to positions in the array. A node has a raw feature index in `input`, an output slot in `output`, and −1 for unused fields. Both are −1 for hidden nodes. Every node, including each input and output, applies tanh.

```text
value[i,t] = tanh(bias[i] + raw_input_if_present
                  + sum(weight × value[src, t − lag]))
```

Initialize previous activations to zero once per window. Lag-zero edges use the current step. Lag-one edges read only the prior state. Gather the node indices in `state` after completing a step. Return the transformed outputs ordered by output slot.

The binary parity file has shape `[16, 8, 28]` in little-endian float32. It contains the first 16 selected validation input sequences followed by predictions from the reloaded binary in each row. The maximum discrepancy for the selected model was 2.96e−8 with independent NumPy evaluation and 3.58e−7 in the CPU PyTorch port.

## Reproduction

Use Python with NumPy. The first command verifies the archived graphs and sample predictions offline. To repeat training, prepare the same sample tensors first. Use x64 LLVM-MinGW clang++, CMake, mingw32-make and the pinned EXACT checkout in `Research/exact`. Run from the Sift root and select a new search output folder.

```powershell
$dir = 'Approaches/11-EXAMM-8/Evolution'
python -B "$dir/Verify.py"
python -B "$dir/Verify.py" --samples Checks/Examm8/Samples
& "$dir/Build.ps1" -Compiler clang++.exe
python -B "$dir/Train.py" Checks/NodeBuild/Node.exe Checks/Examm8/Samples Checks/Search8 --budget 120 --iterations 8 --train 256 --valid 192 --seeds 8101 8543 8923
python -B "$dir/Verify.py" --root Checks/Search8/Winners --samples Checks/Examm8/Samples
```
