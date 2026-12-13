# EXAMM - 7 software parity check

[Parity.cpp](Parity.cpp) creates only a D3D11 WARP device. One 64-lane compute dispatch compares the deployed [pair decoder](../Evolution/Pair.hlsl) with [Pair.h](../Evolution/Pair.h), and the two compilations of [Model.hlsl](../External/Model.hlsl), [Context.h](../Context.h), [Material.h](../Data/Material.h) and [Flight.hlsl](../External/Flight.hlsl). [Parity.hlsl](Parity.hlsl) supplies deterministic inputs to both implementations.

Each lane advances 32 contacts. Steps 0 and 17 start new histories. Steps in between reuse both the pair and wall states. The probe varies time step, radii, contact depth, closing and slip speeds, wall orientation and motion, descriptors and neighbourhood features. It checks both state components, including the unused second pair component. Histories stay in float32 registers. This check excludes half-precision storage, geometry, dispatch scheduling in the simulator and full trajectory behaviour.

[Recorded results](parity.csv) cover 2,048 samples per channel across 20 channels. The check fails for any nonfinite output or absolute discrepancy of 0.00001 or more. Flight and spin use a stricter limit of 10⁻⁸, and mass uses 10⁻¹⁰ kg. The largest discrepancy was 0.00000119209 m/s on the normal wall response. Both friction coefficient discrepancies stayed below 0.00000006. All three acceleration components matched exactly.

Run in this folder with LLVM-MinGW clang++ on Windows. C++20 enables the generated pair header's aggregate initialization. The compiler can warn about integer remainder operations in the fixed probe inputs.

```powershell
$out = Join-Path $env:TEMP 'Examm7Parity.exe'
clang++.exe -std=c++20 -O2 -static Parity.cpp -o $out -ld3d11 -ld3dcompiler
if ($LASTEXITCODE -ne 0) { throw "Build failed" }
& $out | Tee-Object -FilePath parity.csv
if ($LASTEXITCODE -ne 0) { throw "Parity check failed" }
```
