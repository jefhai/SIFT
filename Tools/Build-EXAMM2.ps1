param([string]$Compiler="clang++.exe",[switch]$Check)
$ErrorActionPreference="Stop"
$project=Split-Path $PSScriptRoot -Parent
$assets=Join-Path $project "Assets/StreamingAssets/Approaches"
$out=Join-Path $assets "04-EXAMM-2"
$temp=Join-Path $project "Temp/SiftTools"
New-Item -ItemType Directory -Force -Path $temp,$out | Out-Null
Push-Location "$project/Approaches/04-EXAMM-2"
try {
    # Keep each scene self-contained while using exactly the same initial conditions.
    Copy-Item -LiteralPath "$assets/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
    & $Compiler -std=c++17 -static -O3 -Wall -shared EXAMM2.cpp -o "$out/EXAMM2.dll" -ld3d11
    if($LASTEXITCODE){throw "Failed to build EXAMM2.dll"}
    & $Compiler -std=c++17 -static -O3 -Wall Compile.cpp -o "$temp/EXAMM2-compile.exe" -ld3d11 -ld3dcompiler_47
    if($LASTEXITCODE){throw "Failed to build kernel compiler"}
    & "$temp/EXAMM2-compile.exe" $out
    if($LASTEXITCODE){throw "EXAMM - 2 kernel compilation failed"}
    if($Check){
        & ./Parity.ps1 -Compiler $Compiler
        & ./Smoke.ps1 -Compiler $Compiler -AlsoLegacy
    }
} finally {Pop-Location}
