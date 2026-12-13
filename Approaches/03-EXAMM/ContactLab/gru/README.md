# Fixed GRU for one contact

A single network estimates the current normal and tangential forces for a pair of grains. All pairs share the same 890 weights. Each uninterrupted contact needs a separate vector of 12 hidden values. Reset the state at separation. This is a controlled experiment on the [reference contact law](../reference/Reference.cpp). The traces prescribe the motion, so the model's predictions never determine a later input.

## Test results

The frozen network scored 512 steps across eight traces, representing four pairs with mirrored slip histories. Force errors below use the dataset's normalized units. Multiply by 32 to obtain millinewtons.

| State handling | Force | MAE | RMSE | RMSE in mN |
|---|---|---:|---:|---:|
| Carry between steps | Normal | 0.010198 | 0.012489 | 0.400 |
| Carry between steps | Tangential | 0.011617 | 0.015652 | 0.501 |
| Reset every step | Normal | 0.040938 | 0.047133 | 1.508 |
| Reset every step | Tangential | 0.023087 | 0.030437 | 0.974 |

At steps 29–35, paired traces have identical inputs. At step 32 the recurrent predictions had the correct tangential sign on all eight traces. The mean absolute force difference within each pair was 1.499 mN versus 2.196 mN for the reference. Resetting the same network every frame erased that difference. This is a memory ablation. A separately trained memoryless network could perform differently.

No normal prediction was negative. **30 of 512 predictions exceeded the friction limit** computed from the predicted normal force and the input friction coefficient. We scored the raw outputs without any clipping. These results warrant checking force bounds, energy and long-term stability before considering any coupled solver. Here the normal target depends on instantaneous features alone. The analytical contact law already solves these synthetic examples directly with just one scalar of memory.

[Per-step test output](test.csv) · [Normalized metrics](metrics.csv) · [Training and timing log](run.txt) · [Saved weights](weights.txt)

## Training and inference

- The architecture was fixed before scoring. A single [GRU](https://aclanthology.org/D14-1179/) layer with 12 units receives the first 11 normalized CSV columns in order. A linear head returns two forces at the same step. No target values are fed back.
- [Train.cpp](Train.cpp) uses full 64-step backpropagation through time. The objective averages the squared errors for both outputs equally. [Adam](https://arxiv.org/abs/1412.6980) uses 6 traces per batch, β₁ = 0.9, β₂ = 0.999 and ε = 10⁻⁸. The learning rates are 0.003 through epoch 600, 0.001 through 950 and 0.0003 through 1,200. Seed 38641 controls initialization and shuffling. A central-difference gradient check samples every seventeenth parameter.
- Training used 36 traces, with 8 validation traces for checkpoint selection. The minimum validation MSE was 0.000247689 at epoch 405. Training stopped at epoch 605 after 200 epochs without improvement. The test files open only after saving the selected model. Local training time was 0.83 seconds, excluding parsing, gradient verification and testing.
- The measured CPU median was **287 ns per single contact update** using double precision on this machine. One warm-up and seven measured passes each replayed 256 rounds of all eight test traces. The timing includes resetting state between traces and accumulating a checksum. It excludes collision detection, state lookup, reading CSVs and GPU transfers. It cannot predict the frame time of a full grain simulation.

[Inference.h](Inference.h) defines `ContactGRU::update(weights, features, state)`. Start each contact with `ContactGRU::Hidden state{};`. The saved file stores one scalar per line. The update, reset and candidate matrices start at indices 0, 288 and 576. Each has 12 rows of 24 values ordered as 11 input coefficients, 12 hidden coefficients and a bias. The candidate uses the elementwise product of the reset gate and previous hidden state. The update gate gives the fraction of the candidate mixed into the previous state. The output rows start at 864 and 877, each containing 12 hidden coefficients and one bias. At float32 precision the weights need 3,560 bytes and each active contact needs 48 bytes of recurrent state.

## Reproduce

From this folder on Windows with LLVM-MinGW clang++ on the path, use PowerShell. The first invocation reads the archived weights and regenerates the two CSV reports. The second retrains from scratch and replaces the local weights and reports. The exact random initialization and shuffle can differ between C++ standard libraries.

```powershell
clang++.exe -std=c++20 -O3 -DNDEBUG -static -Wall Train.cpp -o "$env:TEMP/SiftContactGRU.exe"
& "$env:TEMP/SiftContactGRU.exe" --replay
& "$env:TEMP/SiftContactGRU.exe" | Tee-Object -FilePath run.txt
```
