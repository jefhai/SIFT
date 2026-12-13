# 06 · EXAMM - 3

Choose **6** in the main menu to load EXAMM3.unity and EXAMM3.dll. **Tab → Scoop substeps** switches between Auto and Off. The scene owns its weights, GPU buffers and history. Press **Esc**, then **5** to compare TRACE or **4** to return to the untouched EXAMM - 2.

[Full-bed comparison](../05-TRACE/Benchmark/results/Report.html) · [Measurements](../05-TRACE/Benchmark/README.md) · [Training](../05-TRACE/Training/README.md)

## What changed

The experiment tests an evolved recurrent cell with a graph of neighbouring contacts. The architecture follows the local state and attention equations in [TRACE](https://arxiv.org/html/2609.02991v2) and reuses the [earlier EXAMM search](../03-EXAMM/ContactLab/resting/Methods.md). The original [EXAMM paper](https://www.se.rit.edu/~travis/papers/2019_gecco_examm.pdf) describes neuroevolution over recurrent architectures.

[EXAMM3.cpp](EXAMM3.cpp) uses the same [D3D11 host](../05-TRACE/GraphScene.h) as TRACE. The [kernel builder](../05-TRACE/Compile.cpp) defines EXAMM3 for this scene's shaders and places them alongside EXAMM3.dll. Both decoders, encoders and attention projections were trained with this cell. The two DLLs have separate runtime state and compiled payloads. The archived EXAMM - 2 DLL is not loaded as a dependency.

The [graph adapter](../05-TRACE/Training/Examm.py) learns a mapping from four edge features and four endpoint-context values to six varying inputs of [genome 947](../04-EXAMM-2/Genome.hlsl). Five inputs with delayed connections stay constant. Three recurrent values persist through time, and a fourth output enriches the current message. The original evolved topology and its weights are frozen. A new architecture search on graph sequences remains open. The reported 726 trainable parameters exclude the frozen genome. There are 840 trainable parameters in the compact GRU comparison.

Both scenes share the [graph mechanics, support and substeps](../05-TRACE/README.md). They retain every grain ID and radius. Neither tracks angular velocity in gameplay. The prior [rotation test](../04-EXAMM-2/Dense3D/README.md) remains available separately. No Unity rigid bodies or PhysX contacts participate in solving the litter.

## Interpretation

On the three matched Auto strokes EXAMM - 3 had lower average GPU time and lower 99th-percentile penetration during the dig than TRACE. TRACE had lower net one-second displacement on average. The controllers evaluated different numbers of contacts and produced different pickups. These results measure entire solvers and cannot isolate the speed or accuracy of the recurrent cell. The [small held-out numerical tests](../05-TRACE/Training/README.md) also split the results between average trajectory error and final position error.

Rebuild from the Sift root with `./Tools/Build-Graph.ps1 -Compiler clang++.exe -Check`. The [graph regression](../05-TRACE/Parity/README.md) compares this scene's D3D11 kernels to a PyTorch replay through the second message block and semi-implicit update.
