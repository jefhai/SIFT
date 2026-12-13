# TRACE and EXAMM - 3 shader parity

The [compiled graph test](#compiled-graph-test) checks discovery, attention, memory, message passing and pre-projection integration together. The function test below isolates each exported operation.

## Exported functions

[Parity.cpp](Parity.cpp) compares the generated [Networks.hlsl](../Training/Networks.hlsl) with the reference outputs recorded by [Export.py](../Training/Export.py). The default branch uses the trained GRU. The second branch defines `EXAMM3` and uses the evolved recurrent cell. Both probes compile as Direct3D 11 compute shaders with optimization level 3.

All **2,880 scalar comparisons passed** on the test GPU. The largest discrepancies by component were

| Model | Normal force, N | Tangential force, N | Friction coefficient | External acceleration, m/s² |
|---|---:|---:|---:|---:|
| TRACE | 6.36 × 10⁻¹² | 1.68 × 10⁻¹² | 8.98 × 10⁻⁸ | 2.86 × 10⁻⁶ |
| EXAMM - 3 | 2.18 × 10⁻¹¹ | 2.50 × 10⁻¹² | 4.32 × 10⁻⁷ | 5.76 × 10⁻⁶ |

## Replay

From the project root on a Windows machine with LLVM-MinGW on PATH and hardware Direct3D 11, run

```powershell
./Approaches/05-TRACE/Parity/Parity.ps1
```

To save a new report, add `-Report ./Checks/TraceParity/replay.txt`. To validate the inputs and compile both kernels without creating a GPU device, add `-CompileOnly` instead. The saved [comparison](Results.txt) contains SHA-256 hashes for the shader, both reference tables and exported weights.

## What is compared

[GRU.txt](../Training/GRU.txt) and [EXAMM3.txt](../Training/EXAMM3.txt) each contain 32 probes. The exporter samples eight edges at each of four observations from held-out packs. Each row contains 50 inputs followed by 45 reference outputs. Only input fields are uploaded. Every output lane begins as a nonfinite sentinel to detect missed writes.

The test compares node and edge embeddings, initial memory, attention score and value, updated memory, both rounds of messages and node updates, external acceleration, raw normal and tangential force and the friction coefficient. Edge embeddings and updated memory are produced by the shader before the downstream calls. Context, previous memory, node features and neighborhood sums are supplied by the recorded graph. This isolates the exported functions. Separate tests must cover neighbor finding, graph-wide attention normalization, impulse projection, contact bookkeeping, multi-step dynamics and performance.

For each reference value `y`, the allowed absolute discrepancy is `0.0001 × scale + 0.00002 × |y|`. The scale is 1 for embeddings, activations, acceleration and friction. For normal and tangential force the scale is the training force constant 0.000045 N. The absolute force allowance is therefore 4.5 nN before the relative term. Each group reports maximum absolute error and RMS error in the original units, plus the maximum fraction of the per-value tolerance. Normal force must be nonnegative and the sigmoid friction output must lie between 0.1 and 1 within rounding.

An initial comparison exposed a mismatch in friction decoding. The training path omitted the sigmoid used by the exported predictor. Both models were retrained with the same bounded coefficient before the saved comparison. Downstream kernels embedding the old constants require recompilation.

## Compiled graph test

[GraphParity.cpp](GraphParity.cpp) loads each scene's actual `IndexNodes.cso`, `Encode.cso`, `Memory.cso` and `Advance.cso`. Both branches passed [the recorded GPU comparison](GraphResults.txt). Each branch processed **80 active grains across eight frames**, with **1,638 directed edge visits, 1,236 cache hits, 172 departures, 62 recontacts and zero overflows**. These counts include both directions of each interaction. An edge that has returned after a gap counts as a fresh contact.

Maximum absolute error in any individual component across the eight frames was

| Branch | Recurrent state | Acceleration, m/s² | Velocity, m/s | Position, m |
|---|---:|---:|---:|---:|
| TRACE | 4.77 × 10⁻⁷ | 7.82 × 10⁻⁵ | 1.56 × 10⁻⁷ | 4.66 × 10⁻¹⁰ |
| EXAMM - 3 | 7.15 × 10⁻⁷ | 7.82 × 10⁻⁵ | 1.64 × 10⁻⁷ | 3.73 × 10⁻⁹ |
| Acceptance limit | 10⁻⁴ | 10⁻³ | 3 × 10⁻⁶ | 10⁻⁷ |

[GraphCases.py](GraphCases.py) loads the packaged [weights](../Training/weights.json) into the CPU model defined by [Train.py](../Training/Train.py). It selects the first eight observations of held-out pack 20. The CPU model computes attention, two message rounds, acceleration and a single velocity-first integration step at 480 Hz for each recorded input. It carries the recurrent vector only for edges present in two consecutive observations. Both CPU and GPU begin every observation with the same recorded positions and velocities. Only memory is fed forward. This isolates graph and integration error from accumulated trajectory divergence.

The CPU fixture lists unordered grain IDs. The C++ reader independently enumerates every pair, checks that members are closer than 1.04 times their summed radii and verifies the history counts. The GPU uses its spatial grid. The host inspects each frame, validates every directed neighbor ID and its four memory values, checks page links and allocation counters and compares the hit count exactly. The largest degree was ten, spanning three pages of four neighbors each. All 2,048 pool counters are reset at every step. A fixed tool pose outside the pack excludes the scoop. No projection, sleep transitions or adaptive substeps run here. The two branches release resources between runs.

This test can detect changes in the integration and exported model implementation. The tiny graph has one private allocator pool per grain. It does not measure full-bed contention, physical accuracy, frame rate or long-term stability.

### Replay the compiled shaders

From the Sift root, use the packaged [fixture](GraphCases.bin) and the Windows Direct3D 11 shader binaries. The script compiles the host only. The graph buffer uses the same two-bank layout as the simulator and occupies about 800 MiB even at 80 grains.

```powershell
./Approaches/05-TRACE/Parity/GraphParity.ps1 -Report ./Checks/TraceParity/graph.txt
```

Use `-CpuOnly` to check the fixture without a GPU. The report includes SHA-256 hashes of the fixture, weights and eight loaded shader files. Recompile those scene shaders after updating the graph or weights. A cached shader with older weights will be compared against the new fixture and should fail.

To regenerate the fixture, create the original pack file following [the data generation instructions](../Training/README.md) and use the CPU Python environment described there. No optimization or training is needed. These commands assume that the generator wrote `Checks/TRACE-Training/packs.bin`.

```powershell
python -B ./Approaches/05-TRACE/Parity/GraphCases.py ./Checks/TRACE-Training/packs.bin ./Checks/repeat.bin
./Approaches/05-TRACE/Parity/GraphParity.ps1 -Cases ./Checks/repeat.bin
```

Two independently generated pack files reproduced the 96,188-byte fixture byte for byte on this machine. The fixture starts with the eight bytes `SIFTG001` and little-endian unsigned 32-bit grain and frame counts. Each frame stores four undirected counts, position and radius vectors, velocity and wake-state vectors, sorted edge keys and two reference blocks in GRU then EXAMM3 order. A reference block stores three-component acceleration, velocity and position for each grain, followed by four floats per edge for memory. All vector components use single precision.
