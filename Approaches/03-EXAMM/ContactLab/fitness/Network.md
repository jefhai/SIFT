# Streaming candidate evaluator

[Network.h](Network.h) turns a trained EXAMM contact genome into a reusable CPU evaluator during selection. Construction extracts the model once. Each step consumes eleven normalized values and emits normalized normal and tangential force for that same step. The [contact schema](../reference/README.md) defines the scaling, signs and 2 µs interval. Multiply both outputs by 0.032 to obtain newtons.

```cpp
#include "Network.h"

fit::Network candidate(genome);
candidate.reset();                    // Start of a new contact.
for (const auto& row : observations) {
    auto f = candidate.step(row.data());
    // f.fn and f.ft are the raw normalized predictions.
}
```

Use a separate instance per concurrently evaluated history, or reset and reuse one instance for successive contacts. Construction copies the needed parameters and topology. It does not retain the genome. The step and reset functions allocate no memory. Callers can apply constraints after reading the raw force. The evaluator keeps the model's own recurrent signal unchanged.

## From trained genome to streaming state

The constructor reads the selected vector from `get_best_parameters()`. [EXACT's public input-edge API](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn_genome.cxx#L900-L918) omits disabled links. Those links still take up weight slots. A temporary in-memory [native stream](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn_genome.cxx#L3634-L3758) gives the complete slot order and delay metadata. The constructor advances past every slot while retaining only enabled, reachable edges and their endpoints. This expects an EXAMM genome whose reachability flags are current, as they are after training or loading.

Nodes use the same bounded biases and gate weights as the upstream evaluator. Link weights retain their original values under the [RNN prediction convention](https://github.com/travisdesell/exact/blob/16c19994e5cab1869fd50ec7b2a78edc62af8b32/rnn/rnn.cxx#L303-L328). Direct inputs keep their original summation order. Recurrent edges deposit weighted values into future destination slots. This preserves the chronological order of arrivals for different delays. The CPU retains delayed values even if a material property changes within a trace.

The five supported cells are simple tanh, UGRNN, MGU, GRU and delta. The reader targets EXACT revision `16c19994e5cab1869fd50ec7b2a78edc62af8b32`. Use the same ABI to train, save and reload a genome. Dropout, incomplete parameter vectors, unknown cells, incompatible features, noncausal direct connections and unreachable force outputs are rejected. The native decoder is for trusted local training output.

## Metadata for profiling

Treat the public vectors as read-only. `nodes` is in topological order. Each node exposes its original innovation `id`, `kind`, `layer`, `depth`, `name` and weights `w`. Its `input` and `output` are zero-based feature and force indices or −1 where inapplicable. Each entry in `links` or `skips` has its own innovation `id`, zero-based `src` and `dst` indices into `nodes`, weight `w` and delay `lag`. The direct link delay is zero.

| Member | Interpretation |
|---|---|
| `activeNodes`, `activeEdges`, `delayedEdges` | Live nodes, live direct links, live delayed links |
| `parameters`, `storedParameters` | Live parameter count and total saved vector length |
| `simpleNodes`, `ugrnnNodes`, `mguNodes`, `gruNodes`, `deltaNodes` | Counts by cell type, including live input and output cells |
| `tanhOps`, `sigmoidOps` | Nonlinear function calls per evaluated step |
| `multiplyOps`, `addOps` | Scalar arithmetic before compiler optimization, counting each link as a multiply plus accumulation, each subtraction as addition and delta parameter offsets as constants |
| `stateWords`, `maxLag` | Compact GPU float count per contact and largest explicit delay |

The arithmetic counts exclude function internals, indexing, setup, loads, stores and any redundant shader recomputation. Use actual timing to evaluate throughput. The state count follows [the GPU exporter](../gpu/Export.cjs). Each gated cell needs one persistent value. A delayed source shares a ring sized by its longest delay. A gate's previous value already covers delay one, and constant radius, mass and material inputs can be reconstructed from current features and contact age. A purely feedforward candidate can use zero persistent words. The CPU's own work buffers have a different layout.

## Verification

[NetworkTest.cpp](NetworkTest.cpp) compares both output components of every sample to upstream `get_predictions`. It checks eight validation histories, eight test histories and a synthetic input sequence that varies even the normally constant material properties. Each history has 64 steps, and the same network instance is reset between histories. The test is a separate executable and does not supply held-out data to selection.

| Saved model | Nodes | Direct | Delayed | Live / stored weights | GPU words | Max absolute difference | CPU ns/step |
|---|---:|---:|---:|---:|---:|---:|---:|
| [955](../evolution/README.md) | 15 | 36 | 11 | 72 / 72 | 36 | 0 | 155.3 |
| [965](../short/README.md) | 19 | 66 | 18 | 136 / 137 | 7 | 0 | 264.0 |

The broader local run checked **201 genome files** including saved copies, 86 with unused parameters. It covered all five cell types, with zero maximum difference over 1,088 steps per file using both the original pilot libraries and the derived fitness libraries. The two archived winners are sufficient to repeat the default test. Each CPU figure is the median of seven batch averages from the original library build. Each batch replays the eight test contacts 256 times, including resets and a checksum. It excludes model construction, pair detection, physics integration, GPU work and rendering.

## Repeat the parity test

From this directory, build the [fitness libraries](Build.ps1) with LLVM-MinGW and CMake on PATH, then compile against the matching derived headers. The seeded library reads `SIFT_SEARCH_SEED` during construction. Set it before running.

```powershell
$build = [IO.Path]::GetFullPath("$PWD/../../../../Checks/FitnessBuild")
./Build.ps1 -LibrariesOnly -Build $build
$lib = "$build/libs"
$env:SIFT_SEARCH_SEED = '1234'
$flags = @('-std=gnu++20','-O3','-DNDEBUG','-static','-include','../../../../Research/EXAMM-pilot/WindowsCompat.h',"-I$build/derived")
$libs = @("$lib/examm/libexamm_strategy.a","$lib/time_series/libexact_time_series.a","$lib/common/libexact_common.a","$lib/weights/libexact_weights.a","$lib/rnn/libexamm_nn.a")
& clang++.exe @flags NetworkTest.cpp '-Wl,--start-group' @libs '-Wl,--end-group' -lpthread -o "$build/NetworkTest.exe"
if ($LASTEXITCODE) { throw 'Compilation failed' }
& "$build/NetworkTest.exe"
```

Additional arguments may name contact genome files or directories containing compatible `.bin` snapshots. The executable scans those directories recursively and fails if either force differs by at least 1e−10 or an archived model's storage count changes.
