# A shared recurrent force model for grain contacts

The evolved network distinguishes contacts with exactly equal present inputs and different slip histories. Preserving each pair's state reduced held-out tangential MAE by **44.1%** compared with resetting the same network before every sample. It still exceeded the friction bound in **32 of 512** test samples. Keep this contact model experimental.

## What was learned

The [reference generator](../reference/README.md) supplies 64 samples per simulated contact at 2 µs intervals. Each input gives the current radii, reduced mass, compression, signed normal and slip velocities, stiffnesses, damping ratios and friction coefficient. Stored tangential displacement and both reference forces are excluded from the inputs. The network predicts current normal and signed tangential force. It receives no future samples, pair ID, frame index or target history.

[Search.cjs](Search.cjs) used 36 complete training contacts and 8 complete validation contacts. Mirrored histories stay in the same split. Only the 44 training and validation files enter the search directory. [inputs.csv](inputs.csv) records their SHA-256 hashes. All 11 inputs and two targets use the generator's physical scales with no fitted normalization. Time offset is zero.

Three concurrent CPU runs each requested 1,000 candidates, four worker threads, three islands of eight, two mutations and 20 backpropagation iterations. The search allowed simple tanh, UGRNN, MGU, GRU and delta cells. Each logged 1,004 insertions, including work in flight at the stopping check. The fitness criterion was the **sum** of the two component mean squared errors, averaged across validation histories. [EXACT's loss implementation](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn.cxx#L497-L519) defines this convention.

| Run | Best candidate | Validation loss | Elapsed seconds |
|---|---:|---:|---:|
| 1 | 953 | 0.00137401 | 25.52 |
| 2 | 900 | 0.00133067 | 31.72 |
| **3** | **955** | **0.00084072** | **22.94** |

[summary.csv](summary.csv) records all three run winners. Selection used validation loss alone. The [saved winner](winner.bin) has 72 parameters, 11 inputs, two minimal gated units (MGUs), two tanh outputs, 36 direct links and 11 delayed links. The longest explicit delay is eight samples. The gates can retain information over longer intervals. The exported [graph](graph.json) stores weights once and uses node IDs for the link endpoints.

## Held-out tests

All predictions are raw. Errors below are fractions of **32 mN**, the common force scale. The eight held-out histories represent only four independent scenarios with mirrored slip. Consecutive samples share history.

| Method | Normal MAE | Normal RMSE | Tangential MAE | Tangential RMSE |
|---|---:|---:|---:|---:|
| Always zero | 0.091023 | 0.095163 | 0.025098 | 0.033593 |
| Reset every sample | 0.025673 | 0.030013 | 0.028648 | 0.037210 |
| Reset at contact start | 0.018324 | 0.022689 | 0.016025 | 0.021545 |

With persistent memory the mean absolute errors were **0.586 mN normal** and **0.513 mN tangential**. No normal force was tensile. In 32 samples the predicted tangential magnitude exceeded friction coefficient times predicted normal force. The [manual GRU](../gru/README.md) had smaller errors on both components. Different model sizes, optimizers and budgets limit conclusions about architecture search in general.

A [history check](history.csv) compares each odd-numbered test file with its even partner at zero-based steps 29 through 35. All eleven instantaneous inputs match in this window. Resetting every sample made the two tangential forces identical. Preserving state gave the correct direction of the difference at all 28 paired samples. Its mean absolute gap was **1.247 mN** against the reference **2.196 mN**. This is evidence of memory with substantial magnitude error. [test.csv](test.csv) gives every prediction and [report.txt](report.txt) includes both splits.

## Streaming implementation

Use one [ContactModel](Model.h) per live contact, preserving grain order and the sign of the tangential coordinate. Reset on separation before any new contact uses this state. Weights are constants shared by all instances. Each instance holds two gate states, a ring cursor and four buffers of pending weighted contributions. No upstream framework or training code runs in the streaming step.

```cpp
#include "Model.h"

ContactModel pairState{};
// At every 2 microsecond step of this same contact, with quantities in SI units
double x[] = {ra / .0016, rb / .0016, mred / .000013, compression / .000020,
              vn, vt, kn / 300., kt / 300., zn / .25, zt / .25, mu};
const auto force = pairState.step(x);
double normalN = force.fn * .032;
double tangentN = force.ft * .032;
// On separation
pairState.reset();
```

The Windows x64 C++ build used 312 bytes per active contact. [Score.cpp](Score.cpp) found **zero maximum absolute difference** between the streaming header and the upstream full-sequence evaluator over both components of all 1,024 validation and test samples. It also reproduced the saved validation loss. The scorer passes zero placeholders in the reference evaluator's target argument.

On the measured CPU, the median of seven timed batches was **137.5 ns per contact step**, each batch repeating eight 64-step test histories 256 times with one reset per history. The measurement includes double-precision inference and a checksum. It excludes neighbor discovery, pair-state lookup, transfers, integration and rendering. It uses a small repeatedly accessed working set. Large-bed throughput and stability under force feedback remain unmeasured by this test. The 2 µs reference timestep, one tangential axis and prescribed motion limit direct use in the simulator.

## Reproduction

Use Node.js 18 or newer, PowerShell, LLVM-MinGW and the Windows x64 libraries from [the pilot CMake build](../../../../Research/EXAMM-pilot/README.md) with EXACT revision `16c19994e5cab1869fd50ec7b2a78edc62af8b32`. No Node packages are required. From this directory, replay the selected candidate into a new directory.

```powershell
New-Item -ItemType Directory -Path ../evolution-replay | Out-Null
Copy-Item -LiteralPath winner.bin,summary.csv,inputs.csv -Destination ../evolution-replay
./Score.ps1 -Run ../evolution-replay
```

This verifies the selected winner and input hashes, generates the header and graph, compiles the upstream parity check, then writes the predictions, paired differences and report. Use `-Build`, `-Exact` and `-Compiler` to override local paths. To regenerate just the header and graph from the archived binary, run `node generate.cjs`. Its decoder targets this Windows little-endian serialization format and the supported cell types.

For three new searches, use a fresh directory. Evolution is stochastic. Verify the new model's parity before using it.

```powershell
node Search.cjs ../evolution-rerun ../../../../Research/EXAMM-pilot/build/search.exe
./Score.ps1 -Run ../evolution-rerun
```
