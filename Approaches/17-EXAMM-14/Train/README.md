# EXAMM‑14 litter checkpoint

The interactive litter scene uses the [432-update motion fit](../../16-EXAMM-13/Train/Duration/README.md) from the extended training experiment. The original EXAMM‑13 scene retains its 144-update weights. These two builds share the same input clock, learned route selection, spatial schedule, sphere interaction and two passes of the pair and surface networks. The outputs of the supported-grain motion network and its learned transport activation differ.

[Export.py](Export.py) regenerates [Motion.hlsl](Motion.hlsl) and [Bed.hlsl](Bed.hlsl) directly from [motion.json](../../16-EXAMM-13/Train/Duration/motion.json) and [transport.json](../../16-EXAMM-13/Train/Duration/transport.json). It verifies that the frozen pair, wall and attenuation coefficients still match [the original edge network](../../16-EXAMM-13/Train/Edge.hlsl). The learned output scale squared in mm² per 2.5 ms step is

~~~text
0.4666268² + 2.1523201 ‖mean neighbour displacement‖² + 0.9251615 ‖support displacement‖²
~~~

The full-bed timing and accuracy tests use this deployed checkpoint. The separate Sand experiments have their own datasets and evaluation protocol.

## Export and verification

From the EXAMM‑14 approach directory, run `python.exe -B Train/Export.py --check` to verify the included shaders using Python 3.10 or newer. Omit the flag to regenerate them. For independent numerical verification, prepare [the EXAMM‑13 data](../../16-EXAMM-13/Data/README.md) and the EXAMM‑10 feature extractor as specified in the [proposal check](../../16-EXAMM-13/Test/Proposal.md). Then run the following with LLVM-MinGW, NumPy and PyTorch.

~~~powershell
./Train/Verify.ps1 -Legacy D:/Examm10 -Data D:/Examm13/Data -Work D:/Proposal14
~~~

The [recorded comparison](Proposal.csv) uses the D3D11 software device. All 589,824 receiver decisions and all movement gates matched PyTorch across 9,216 histories of 64 steps each. The maximum displacement difference after the output activation was 0.00000259 mm or less. The largest absolute state error was below 0.00000069. This test forces the supported route on validation histories. The [native benchmark](../Bench/README.md) also exercises the remaining routes and contact exchanges in free evolution.
