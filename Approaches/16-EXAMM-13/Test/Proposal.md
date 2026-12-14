# Supported motion proposal parity

All seven initial candidates passed. Across 4,128,768 paired evaluations the receiver and nonzero decisions agreed exactly. The largest proposal difference was 0.00000264 mm or less, and every recurrent component stayed within 0.00000114 of the PyTorch value.

[Measured results and file digests](Proposal.csv) · [PyTorch comparison](Proposal.py) · [Shader harness](Proposal.hlsl) · [D3D11 WARP host](Proposal.cpp)

For every candidate, the software D3D11 runner compiles the actual `Features.h`, `Bed.hlsl` and `Motion.hlsl` includes at shader model 5, optimization level 3. PyTorch independently loads the graph and transport parameters from JSON. The two implementations start with zero hidden state. Both evaluate the active receiver, recurrent motion decoder, binary movement decision and supported motion head. An inactive receiver clears the recurrent state. All four state words are checked at every update.

The input consists of 64 EXAMM‑13 validation scenes, each with 144 grains and a 64-step history spanning the scheduled stop. The 9,216 histories include 589,824 observations per candidate. They come from the DEM trajectory extractor and use recorded positions and prior displacements. The runner forces the supported route, including for grains that a free-running simulation might classify as airborne. This isolates the exported proposal code. The spatial schedule, pulse branch, release decision and later pair and wall exchange passes are outside this check.

The predeclared pass conditions require zero mismatches in the receiver and nonzero motion decisions, maximum vector error below 0.0001 mm for both the raw and transformed proposals, and maximum absolute recurrent component error below 0.0001. WARP uses the CPU. The results measure numerical agreement with the fitted model, independent of GPU timing or physical accuracy.

The follow-up [transport](Transport.csv), [adaptive](Adaptive.csv) and [context](Context.csv) runs used the same tolerances. For the packaged **Middle** checkpoint the largest difference after the output activation was 0.00000215 mm. All 589,824 receiver and movement decisions agreed.

## Reproduce

From the EXAMM‑13 scene folder, build with LLVM-MinGW and run with Python, NumPy and CPU PyTorch. The first input must contain the EXAMM‑10 `Evolution/Window.dll` extractor. Generate the EXAMM‑13 validation corpus before replay. Each model folder needs the two shader includes and their paired `motion.json` and `transport.json` files. The working folder should be a separate scratch directory.

~~~powershell
$old = '../../../Checks/Examm10'
$run = '../../../Checks/Examm13'
$work = "$run/Core/Parity"
New-Item -ItemType Directory -Force -Path $work
clang++.exe -std=c++20 -O2 -static -municode Test/Proposal.cpp -ld3d11 -ld3dcompiler_47 -o "$work/Proposal.exe"
python -B Test/Proposal.py $old "$run/Data" $work "$run/Joint" "$run/Search" "$run/Refit" "$run/Anchor" "$run/Center" "$run/D12" "$run/Dense" --out Test/Proposal.csv
python -B Test/Proposal.py $old "$run/Data" $work Train --out "$work/Packaged.csv"
~~~

Supply a single model directory in place of the seven scratch candidates to check one independent export. SHA‑256 digests cover the exact bytes of each include and parameter file. Line ending conversion during checkout can change those hashes.
