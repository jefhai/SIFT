# EXAMM with the full Grain simulation

**The [EXAMM scene](../../Approaches/03-EXAMM/README.md) uses [the second model](v2/README.md).** This page records the original pilot. The [streaming port](runtime/README.md) enabled single-step inference. The first model struggled on [six more challenging motions](evaluation/README.md). A [larger training set](diverse/README.md) and a new change-in-occupancy target led to the current model. Evolution runs offline and the frozen network runs once per simulated 1/60 s in EXAMM.dll.

## Original pilot

The search finished in seconds on this small dataset. A saved model replayed an entire short scoop history in about 0.1 ms per prediction. The results give no evidence of a speedup in SIFT or a physically accurate replacement for the contact solver.

Open [Comparison.html](results/Comparison.html) locally. Switch between 12 and 19 slats and move the cursor along each test trajectory. The teal curve is the GPU calculation, orange is the network and grey is the current mass carried forward as a forecast.

## What ran

The [upstream repository](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) is checked out under [Research/exact](../exact/) at commit `16c19994e5cab1869fd50ec7b2a78edc62af8b32`. This is a shallow clone of main. The checkout is unchanged. A local CMake project uses only the threaded CPU training path. The [compatibility header](WindowsCompat.h) supplies missing includes and POSIX call equivalents on MinGW. Dropout is disabled. The upstream checkout and training executables stay outside the simulator. No top-level licence file was found.

[Wang et al.](https://link.springer.com/article/10.1007/s11831-024-10199-z) review both learned contact response and particle-motion prediction. The distinction matters here. EXAMM is a time-series architecture search. [Its training loop](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/multithreaded/examm_mt.cxx#L42-L68) generates models, trains their weights and compares candidates. Once a model is selected, [prediction](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn_genome.cxx#L1372-L1389) takes the saved weights. No evolution runs at prediction time.

**All training, validation and test labels in this folder come from the full GPU solver.** The [exporter](ExportGrain.cpp) uses Grain's shipped bed and GPU kernels directly. It retains all 1,850,398 grains throughout 20,160 substeps. Settled particles use the same sleep policy as the simulator. The [verification manifest](data/verification.json) records 12 complete trajectories, 2,520 frames, input hashes, timing and particle checks. The exporter took 35.666 s including readback and checking. Each saved row contains eight aggregate observations. No multi-gigabyte particle dumps or Talus examples are used for this model.

The target is **mass inside the moving basket region 100 ms in the future**. The input includes measured current occupancy. While the tool is submerged this region also contains bed material. Read [GrainData.md](GrainData.md) for the definition and all trajectories. No real-world mass observations are present.

## Run and evaluation design

- Eight complete trajectories trained the models, two selected the winner and two tested it. All share the same initial packing. The tests use held-out slat counts with related motions. There are 408 overlapping test forecast pairs from just two independent strokes.
- The [preparation and scoring program](Probe.cpp) divides the eight columns in CSV order by fixed factors of 23, 0.15, 0.10, 1, 0.35, 0.35, 3 and 800. The training command applies one six-frame offset at 60 Hz. Each series starts with a reset. No normalization statistics were fitted on the test files.
- Three four-thread searches used 3 islands of 8 genomes, a requested 1,000 candidates per search, 12 backpropagation epochs per candidate, and a 60 s submission limit. Each logged 1,004 insertions because of the stopping check and in-flight workers. Measured wall times were 4.60, 4.77 and 4.86 s. Search 3, genome 950, won on full-sequence validation MSE. [Search log](results/summary.csv) · [Saved weights and architecture](results/winner.bin).
- The model has 14 enabled nodes, 37 enabled ordinary edges and 10 enabled recurrent edges. The [upstream forward pass](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn.cxx#L351-L414) resets state for each sequence. Each causal replay fills observations only up to the current frame, zeros later slots and reads the output at that frame. It exactly reproduced the full sequence for all 408 validation and 408 test pairs. A second experiment replays 32 rows, padding early history with the first observation.
- Native timing on this Windows x64 PC uses 256 warm-ups and 5,000 predictions per mode. It includes model reconstruction inside get_predictions and the forward pass. It excludes disk, window preparation, collection of occupancy features, GPU synchronization and rendering. The 204-slot history covers one scripted stroke. Long sessions need a validated persistent-state adapter or a fixed window.

## Results on previously unseen strokes

| Forecast | Mean absolute error | Root mean square error | Median call | 95th percentile |
|---|---:|---:|---:|---:|
| Keep the current value | 28.82 g | 62.46 g | — | — |
| EXAMM, causal replay up to 204 frames | 18.87 g | 34.41 g | 98.4 µs | 101.7 µs |
| EXAMM, rolling 32 frames | 26.19 g | 44.70 g | 28.9 µs | 34.4 µs |

The full-history forecast reduced overall absolute error by **34.5%**. It performed worse on the **128 stationary-drain pairs** with both observations between the end of lift and start of tipping. On those pairs it averaged 6.47 g error versus 1.48 g for no change. It also returned negative mass on 36 of 408 test forecasts. These raw errors were retained. The current model is unsuitable for driving real mass transfers. [Test metrics](results/test.txt) · [Predictions](results/test.csv) · [Validation metrics](results/valid.txt).

At 480 substeps/s, a naive full sweep of all particle indices would mean 888,191,040 evaluations per simulated second. A basket forecast at 60 Hz needs only 60 calls. This count comparison ignores sleep and GPU batching. It does not predict the speed of an optimized GPU network. The realistic next steps are [listed in Sift's todo file](../../TODO.md). A useful deployment would calculate a few statistics on the GPU, then run a frozen observer separately from the physical update.

## Reproduce locally

Local Windows x64 tools are in **bin**. They are separate from the simulator. From this folder, replay the selected genome or start a fresh search without rebuilding.

```powershell
./bin/probe.exe test data results/winner.bin replay.csv
./Run.ps1 -Build bin
```

The checked-in data, winner and comparison report work independently of retraining. [Run.ps1](Run.ps1) starts new searches and selects by validation MSE before scoring the held-out data. Separate runs use stochastic evolution and may produce different networks. The binary genome uses the upstream native serialization format. Use the same revision and Windows x64 build for replay.

To build from source, use CMake, LLVM-MinGW clang++ with C++20 and mingw32-make on PATH. The local [CMakeLists.txt](CMakeLists.txt) expects the upstream checkout in the sibling exact folder. It avoids the upstream top-level MPI and sanitizer flags.

```powershell
cmake -S . -B build -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++
cmake --build build --parallel 8
./build/probe.exe valid data results/winner.bin build/valid-replay.csv
./build/probe.exe test data results/winner.bin build/test-replay.csv
./Run.ps1 -Results runs/repeat1
./Report.ps1 -Folder runs/repeat1
```

For new full-population recordings, use `./build/export_grain.exe ../../Assets/StreamingAssets/Approaches/02-Grain runs/new-data` and then `./Run.ps1 -Data runs/new-data -Results runs/repeat2`. Keep the supplied data folder intact for the original comparison.
