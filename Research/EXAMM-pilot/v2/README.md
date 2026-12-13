# V2 · Forecasting the change in scoop occupancy

Open [Comparison.html](Comparison.html) locally to select a stroke and inspect its 100 ms predictions against the GPU measurements. Run `node Compare.cjs` in this directory to regenerate the report from the saved data.

**Use this prediction as an advisory reading.** On four blind strokes the displayed forecast cut root mean square error by 24% relative to keeping the latest observation. Mean absolute error improved by only 0.14 g. On six additional challenge strokes the displayed forecast had higher mean absolute error than keeping the latest measurement. Physical mass and contact updates should stay with the GPU solver.

## What changed

The [original model](../README.md) estimated occupancy directly. This version predicts the **change in grams over 100 ms**. It takes the same eight measured features at 60 Hz. Each trajectory starts from a fresh recurrent state.

1. At sample *t*, use only the values from the current row and the network state from earlier rows. The features are slats, world Y, world Z, pitch, Y speed, Z speed, pitch speed and measured occupancy. Divide these by 23, 0.15, 0.10, 1, 0.35, 0.35, 3 and 800, respectively. Position is in metres and angles are in radians.
2. Set the target column `change` to *(held[t+6] − held[t]) / 800*. Keep the last six rows of each file for labels only. EXAMM uses `--time_offset 0` because the label is already aligned. The target column is excluded from the eight inputs. No training examples cross a trajectory boundary.
3. The native [Model.h](Model.h) adds 800 times the predicted change to the measured current occupancy. Its result is the **absolute forecast in grams**. Do not add the current value a second time. The display clamps this result to 0–800 g. Scores below give both the original output and this display convention.

Occupancy counts grains whose centres fall in a rectangular volume moving with the scoop. It includes some surrounding bed when buried and grains passing through the slots. It cannot directly determine supported load or discharge rate. Refer to the [geometry and recording conventions](../GrainData.md).

## Data and model selection

[Search.cjs](Search.cjs) combines the original eight training files and two validation files with [22 new training and four new validation strokes](../diverse/README.md). All trajectories are dry, simulated measurements from the same starting 1,850,398-grain bed. There are 6,780 training pairs across 30 episodes and 1,344 validation pairs across six. The [input manifest](inputs.csv) records their SHA-256 hashes.

Three independent searches launched concurrently with four CPU workers each. Each used 3 islands of size 8, two mutations, 12 training epochs per candidate, a submission cap of 120 seconds and a request for 1,000 candidates. Each trial reported 1,004 insertions including work in flight. Allowed cells were simple tanh, UGRNN, MGU, GRU and delta. Measured trial durations were 26.02, 30.27 and 30.23 seconds. See [the trial results](summary.csv).

Trial 2's [candidate 916](winner.bin) won with a **mean per-trajectory validation MSE of 0.00188593520638** in scaled units. Model selection used this single score before scoring any blind, challenge or original test files. EXAMM averages trajectory MSEs equally. The pooled metrics below weight each forecast equally. They therefore differ slightly on the mixed-length validation set. The clamp was assessed separately after selection, with no motion gate or threshold fitting.

## Results

Each entry is **MAE / RMSE in grams**. Persistence means carrying forward the measured current value. V1 and raw V2 are the signed outputs of the original and residual models. Display V2 is the clamped forecast.

| Split | Pairs | Persistence | V1 | Raw V2 | Display V2 |
|---|---:|---:|---:|---:|---:|
| Validation | 1,344 | 24.53 / 56.04 | 57.52 / 75.37 | 17.88 / 34.82 | 17.36 / 34.66 |
| Blind | 936 | 20.10 / 41.32 | 73.85 / 80.98 | 20.82 / 31.65 | 19.96 / 31.34 |
| Challenge | 1,404 | 25.69 / 52.82 | 45.02 / 58.95 | 27.24 / 41.00 | 26.79 / 40.89 |
| Original test | 408 | 28.82 / 62.46 | 18.87 / 34.41 | 21.50 / 36.28 | 21.46 / 36.27 |

Raw V2 returned negative forecasts on 113 blind pairs and 110 challenge pairs. No V2 predictions exceeded 800 g in the scored data. The display clamp changes the comparison with persistence on blind MAE. It has no effect on individual grain dynamics.

Performance varied by motion. On blind04, a repeated dig, display V2 averaged 33.87 g absolute error versus 24.97 g for persistence. On the shake20 challenge it averaged 51.57 g versus 23.61 g. The 936 blind pairs overlap in time and come from only four episodes. The challenge and original test sets had been used to evaluate V1, so treat those as regression checks. Additional packings, motion families and physical measurements would be needed to infer broader accuracy.

[Per-stroke results](metrics.csv) · [Each forecast and its target](predictions.csv) · [Parity and timing](report.txt)

## Inference and verification

[generate.cjs](generate.cjs) extends the [original standalone generator](../runtime/generate.cjs) to decode a residual winner and skip disabled links. The shipped candidate has 16 enabled nodes, 45 direct and 11 delayed edges, with 100 parameters in the saved vector including disabled connections. Its streaming state occupies **568 bytes** on the tested Windows x64 build. The generated header uses only C++17 and the standard math library. No search or upstream libraries run in the forecast step.

```cpp
#include "Model.h"
#include <algorithm>

ExammModel forecast;  // One instance for the lifetime of each independent scoop.
forecast.reset();     // On a fresh bed or new recording.
// At 60 Hz, whenever the next complete observation arrives in sequence:
const double raw[8] = {double(slats), y, z, pitch, vy, vz, pitchRate, occupancyGrams};
double reading = std::clamp(forecast.step(raw), 0.0, 800.0);
```

Supply the pose at the measurement time. One 60 Hz row spans eight physics steps at 480 Hz. Feed samples in chronological order and start with zero velocities. The 100 ms horizon is measured from observation time. GPU readback and UI latency shorten the prediction time available to the operator. Accuracy after very long sequences, discontinuities, slat changes or missing samples remains unmeasured.

[Score.cpp](Score.cpp) reproduced the saved validation loss and found a **maximum absolute difference of zero grams** over all 4,092 pairs between the streaming header and the upstream batch evaluator on this build. No future inputs enter the streaming model. The reference evaluator receives zeros for its target argument. Median mean inference time was **0.157 µs per sample**, across 2,000 timed batches of 240 observations each after 100 warm-up batches. Each batch includes a reset, scaling and CPU inference. It excludes GPU sampling, synchronization and drawing. No inference speedup for the underlying contact simulation is claimed.

## Reproduce

Use the [pilot build instructions](../README.md) with the same Windows x64 EXAMM revision, LLVM-MinGW and Node.js 18 or newer. The scripts require no Node packages. From this directory, replay the frozen model into a fresh sibling output folder.

```powershell
New-Item -ItemType Directory -Path ../v2-replay | Out-Null
Copy-Item -LiteralPath winner.bin,summary.csv,inputs.csv -Destination ../v2-replay
./Score.ps1 -Run ../v2-replay -Build ../build -Exact ../../exact -Compiler clang++.exe
```

This checks the training and validation file hashes and selected model hash, generates the standalone header, builds the offline scorer and writes the two CSV files and report into the specified run folder. To regenerate only the current header, run `node generate.cjs`. The binary format uses a 32-bit Windows long and byte-sized bool.

To conduct fresh searches, choose a new directory. Trials are stochastic, so different winners and scores are expected. The emitter targets the supported cells and enabled-node layout of this pilot. Retrained graphs with disabled nodes can require extending the emitter before use.

```powershell
node Search.cjs ../v2-repeat ../build/search.exe
./Score.ps1 -Run ../v2-repeat -Build ../build -Exact ../../exact -Compiler clang++.exe
```

A new run does not change the archived model or any solver DLL. Validate a new winner and explicitly rebuild any consuming DLL to use it.
