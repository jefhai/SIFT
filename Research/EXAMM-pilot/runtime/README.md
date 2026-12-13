# Streaming EXAMM forecast

[Model.h](Model.h) is an independent C++17 implementation of the frozen winner. The header uses the standard math library and stores 288 bytes of recurrent state on the tested x64 build. Each sample runs one forward step, with no heap allocation, file access, retraining or sequence replay. It requires neither the EXAMM source tree nor a second DLL.

```cpp
#include "Model.h"

ExammModel predictor;  // Keep this object alive across observations.
predictor.reset();     // Begin each independent trajectory from zero state.
// For each new 60 Hz measurement, in chronological order:
const double sample[8] = {double(slats), y, z, pitch, vy, vz, pitchRate, occupancyGrams};
const double forecastGrams = predictor.step(sample);
```

Use unscaled inputs in the units from [the recorder](../GrainData.md). Speeds are backward differences at 60 Hz, starting at zero. The forecast targets the mass of grain centres in the basket envelope six samples later, or 100 ms after the observation. Account for readback delay separately. One observation corresponds to eight 1/480 s physics steps. Keep a separate predictor for every independent simulation and reset on refill. If samples are lost, reset or reconstruct the missing history before trusting the horizon.

The header preserves the signed output to reproduce the recorded scores, including occasional negative forecasts. Use a nonnegative clamp for a physical readout if needed. Lateral travel, yaw changes, long sequences and different fill levels fall outside the original experiment. The predictor needs measured occupancy and cannot replace the contact solver.

## Generate and test

The checked-in header is ready to use. To reproduce it from the saved winner with Node.js 18+ and a C++17 compiler, run these commands from the EXAMM-pilot directory.

```powershell
node runtime/generate.cjs
clang++.exe -std=c++17 -O3 -Wall -Wextra -static runtime/Parity.cpp -o runtime/Parity.exe
./runtime/Parity.exe
```

[generate.cjs](generate.cjs) decodes the pilot's little-endian Windows binary convention, including a four-byte long and one-byte bool. The export is specialized to fully enabled, depth-ordered graphs of the pilot's supported cell types with its original feature order and fixed scales. Revalidate any new model with the corresponding reference CSV. The generator reads [winner.bin](../results/winner.bin) and writes its SHA-256 in the generated header.

Candidate 950 has eight tanh inputs, a GRU, a delta cell, two UGRNN cells, an MGU and one tanh output. Its 89 parameters include 37 direct and ten delayed links. Three destination queues collect weighted contributions for delays from one through nine samples. This avoids reprocessing earlier observations as each new one arrives.

[Parity.cpp](Parity.cpp) checks all 408 held-out forecasts against both columns of [the original evaluation](../results/test.csv). It uses one persistent predictor for the full history and a separate reset-and-replay predictor for each 32-frame comparison. The largest absolute difference from either rounded reference was below 5 × 10⁻¹⁰ g. This tests runtime equivalence, independently of how accurately the model predicts future occupancy.

The [local run](Parity.txt) measured a median **0.157 µs per sample** across 2,000 timed batches of 210 rows. Each batch includes a reset and in-memory inference with scaling. Timings exclude GPU sampling, readback, rendering and disk I/O. The percentiles describe batch means. Individual calls can take longer.

## Format references

The serialization and mathematical conventions were checked at upstream commit [16c1999](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn). The [binary layout](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn_genome.cxx#L3634-L3769) and [weight and propagation order](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn.cxx#L303-L420) determine how the trained parameters map to scalar operations. No upstream implementation is included in the header.
