# Per-contact GPU replay

This standalone C++ and Direct3D 11 experiment times a shared force calculation with separate recurrent memory for each pair. The probe runs on the same RTX 5070 Ti as Sift. It compiles shader model 5 kernels from the trained [EXAMM 955 graph](../evolution/graph.json), [965 graph](../short/graph.json), and [fixed GRU weights](../gru/weights.txt). An analytical tangential spring with damping and a Coulomb cap uses the same inputs.

## Measured results

| Kernel | GPU state per pair | Median µs per 131,072 pairs | Normal MAE, mN | Tangential MAE, mN | Friction violations / 512 |
|---|---:|---:|---:|---:|---:|
| Analytical | 4 B | 3.52 | <0.000001 | <0.000001 | 0 |
| GRU | 48 B | 11.03 | 0.326 | 0.372 | 30 |
| EXAMM 955 | 144 B | 7.53 | 0.586 | 0.513 | 32 |
| EXAMM 965 | 28 B | 6.78 | 0.249 | 0.518 | 54 |

[Timestamp data](timing.txt) · [All 512 pairs of forces](gpu.csv) · [Metrics including torque and friction projection](metrics.csv)

A dispatch processes 131,072 persistent slots, repeating the eight distinct prescribed test traces. Each slot keeps its own state. A cyclic offset changes lane assignment at every dispatch. The memory belongs to the slot independent of lane order. All slots are born simultaneously and run 64 steps. Frame zero resets the state through conditional reads. Delayed contributions are unavailable until the contact reaches their specified age. The validation path reads back one complete history per distinct trace. A live bed would also require a pair identity table, separation detection, state reclamation and per-pair ages.

Each model gets one warm-up plus seven measured 64-dispatch sequences. Each D3D11 timestamp interval is divided by 64. Disjoint intervals are excluded. The table reports median step costs, not full-frame or independent-collision throughput. The small feature bank stays cache-friendly. These timings exclude broad phase, feature extraction, contact discovery, dynamic pair tracking, force accumulation, integration and rendering. They include writing raw predictions and a small diagnostic buffer. The neural timings exclude post-prediction clamping. GPU load and clock rates affect the timings.

## Storage and checks

[Export.cjs](Export.cjs) emits graph operations into [Shared.hlsl](Shared.hlsl). Memory is laid out as a plane per scalar for contiguous accesses. Only time-varying lagged outputs get a history ring. The contact's fixed radii, mass and material inputs can be recomputed at the earlier age. One-step links from gated hidden states reuse their previous value. The test rejects changes in fixed properties during a contact. The 965 kernel uses 28 bytes because its six hidden states and previous compression are sufficient. There is no pair lookup or age counter in the quoted byte counts.

[Verify.cjs](Verify.cjs) compares all single-precision GPU force pairs with the double-precision CPU runs. The maximum component difference was 6.11 × 10⁻⁷ in scaled units. It checks for tensile normals and for tangential forces exceeding μ times predicted normal force with a 10⁻⁷ tolerance in scaled units. The torque error uses the lever arm on particle A, radius minus half the overlap. Separate projected errors clamp the normal force at zero and then the shear force to its friction limit.

Run `./Run.ps1 -Compiler clang++.exe` here with Node.js, LLVM-MinGW and a D3D11 GPU. Generated shaders and Replay.exe go into Sift/Checks/ContactReplay. The script refreshes the three measurement files in this folder. To update the interactive view, run `node ../Report.cjs`.
