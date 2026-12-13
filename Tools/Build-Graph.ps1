param([string]$Compiler="clang++.exe",[switch]$Check)
$ErrorActionPreference="Stop"
$project=Split-Path $PSScriptRoot -Parent
$assets=Join-Path $project "Assets/StreamingAssets/Approaches"
$temp=Join-Path $project "Temp/SiftTools"
$trace="$assets/05-TRACE"
$examm="$assets/06-EXAMM-3"
New-Item -ItemType Directory -Force -Path $temp,$trace,$examm | Out-Null
function Invoke-GraphCompiler {
    & $Compiler -std=c++17 -static -O3 -Wall -Wextra @args
    if($LASTEXITCODE){throw "Graph build failed"}
}
Push-Location "$project/Approaches/05-TRACE"
try {
    foreach($out in $trace,$examm){
        Copy-Item -LiteralPath "$assets/04-EXAMM-2/Bed.bin" -Destination "$out/Bed.bin" -Force
    }
    Invoke-GraphCompiler -shared TRACE.cpp -o "$trace/TRACE.dll" -ld3d11
    Invoke-GraphCompiler -shared ../06-EXAMM-3/EXAMM3.cpp -o "$examm/EXAMM3.dll" -ld3d11
    Invoke-GraphCompiler Compile.cpp -o "$temp/GraphCompile.exe" -ld3dcompiler_47
    & "$temp/GraphCompile.exe" $trace $examm
    if($LASTEXITCODE){throw "Graph kernel compilation failed"}
    if($Check){
        Invoke-GraphCompiler Parity/Parity.cpp -o "$temp/GraphParity.exe" -ld3d11 -ld3dcompiler_47
        & "$temp/GraphParity.exe" Training
        if($LASTEXITCODE){throw "Graph inference mismatch"}
        & ./Parity/GraphParity.ps1 -Compiler $Compiler -Build "$temp/GraphIntegration"
    }
} finally {Pop-Location}
