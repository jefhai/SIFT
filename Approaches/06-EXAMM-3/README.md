# 06 · EXAMM - 3

Choose **6** in the main menu to load EXAMM3.unity and EXAMM3.dll. **Tab → Scoop substeps** switches between Auto and Off. The scene owns its weights, GPU buffers and history. Press **Esc**, then **5** to compare TRACE or **4** to return to EXAMM - 2.

[Full-bed comparison](../05-TRACE/Benchmark/results/Report.html) · [Measurements](../05-TRACE/Benchmark/README.md) · [Training](../05-TRACE/Training/README.md)

## What changed

The experiment tests an evolved recurrent cell with a graph of neighbouring contacts. The architecture follows the local state and attention equations in [TRACE](https://arxiv.org/html/2609.02991v2) and reuses the [earlier EXAMM search](../03-EXAMM/ContactLab/resting/Methods.md). The original [EXAMM paper](https://www.se.rit.edu/~travis/papers/2019_gecco_examm.pdf) describes neuroevolution over recurrent architectures.

[EXAMM3.cpp](EXAMM3.cpp) uses the same [D3D11 host](../05-TRACE/GraphScene.h) as TRACE. The [kernel builder](../../Tools/Compile-Graph.cpp) compiles this scene’s own [shader](Graph.hlsl) alongside EXAMM3.dll. All grains share the same network weights. The GPU computes features for each active grain and maintains separate history for each directed contact by neighbour ID. Both decoders, encoders and attention projections were trained with this cell. The two DLLs have separate runtime state and compiled payloads. The archived EXAMM - 2 DLL is not loaded as a dependency.

The [graph adapter](../05-TRACE/Training/Examm.py) learns a mapping from four edge features and four endpoint-context values to six varying inputs of [genome 947](../04-EXAMM-2/Genome.hlsl). Five inputs with delayed connections stay constant. Three recurrent values persist through time, and a fourth output enriches the current message. The original evolved topology and its weights are frozen. A new architecture search on graph sequences remains open. The reported 726 trainable parameters exclude the frozen genome. There are 840 trainable parameters in the compact GRU comparison.

## Gravity and scoop correction

[Graph.hlsl](Graph.hlsl) builds on the archived graph. Indexing, incident-edge attention, recurrent contact forces and two message rounds still run. The new Advance stage adds gravity from the simulation constants. Only a touching lower neighbour permits a learned vertical load response. Subtracting the same node's output with no neighbours isolates that response. Its magnitude cannot exceed gravity or the net remaining downward acceleration. No horizontal term from the external decoder enters motion. Reusing acceleration across the two half steps preserves the nominal gravity increment.

[Project](Graph.hlsl) corrects overlap first, then limits quiet-load compensation to the distance the center still lies below its old height. Both half steps use the [tapered scoop](../Scoop.hlsl). The correction leaves genuine upward impulses intact. The loaded response is a stabilization approximation. It does not enforce exact momentum conservation for the pile. The simulation still omits per-grain angular velocity. The [spin experiment](../04-EXAMM-2/Dense3D/README.md) remains separate.

The older full-bed and training measurements above precede this correction. See the [current checks, costs and limitations](../../Research/ScoopWalls/Regression.md). The model weights are unchanged.

## Verification

Build only this graph scene with `./Tools/Build-Graph.ps1 -Compiler clang++.exe -ExammOnly -Check`. The original TRACE assets must be present for the paired read-only comparison. The [new CPU fixture](Parity/GraphCases.py) reuses the original graph sequences and verifies that the TRACE values and all recurrent states match the archived fixture byte for byte. The EXAMM - 3 fixture includes the new gravity and vertical support. The original [model export tests](../05-TRACE/Parity/README.md) still cover the raw network.
