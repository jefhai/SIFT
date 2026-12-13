param([string]$Compiler="clang++.exe",[switch]$Check)
$ErrorActionPreference="Stop"
$project=Split-Path $PSScriptRoot -Parent
$assets=Join-Path $project "Assets/StreamingAssets/Approaches"
$out=Join-Path $assets "03-EXAMM"
$temp=Join-Path $project "Temp/SiftTools"
New-Item -ItemType Directory -Force -Path $temp,$out | Out-Null
Push-Location "$project/Approaches/03-EXAMM"
try {
    # Keep each scene self-contained while using exactly the same initial conditions.
    Copy-Item -LiteralPath "$assets/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
    & $Compiler -std=c++17 -static -O3 -Wall -shared EXAMM.cpp -o "$out/EXAMM.dll" -ld3d11
    if($LASTEXITCODE){throw "Failed to build EXAMM.dll"}
    $defines=if($Check){"-DBENCHMARK"}else{"-DCOMPILE_ONLY"}
    & $Compiler -std=c++17 -static -O3 -Wall $defines Test.cpp -o "$temp/EXAMM-test.exe" -ld3d11 -ld3dcompiler_47
    if($LASTEXITCODE){throw "Failed to build kernel compiler"}
    & "$temp/EXAMM-test.exe" $out
    if($LASTEXITCODE){throw "EXAMM kernel compilation or benchmark failed"}
} finally {Pop-Location}
