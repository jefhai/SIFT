# Run from any directory with LLVM-MinGW and hardware Direct3D 11.
param(
    [string]$Compiler='clang++.exe',
    [string]$Build="$PSScriptRoot/../../Checks/EXAMM2-Parity"
)
$ErrorActionPreference='Stop'
$Compiler=(Get-Command $Compiler -CommandType Application).Source
$Exe=Join-Path (New-Item -ItemType Directory -Path $Build -Force).FullName 'Parity.exe'
$InitialPath=$env:Path
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:Path=(Split-Path -Parent $Compiler)+';'+$InitialPath
    & $Compiler -std=c++17 -O3 -Wall -Wextra -static Parity.cpp -ld3d11 -ld3dcompiler_47 -o $Exe
    if($LASTEXITCODE){throw 'Parity.cpp compilation failed'}
    & $Exe
    if($LASTEXITCODE){throw 'Genome GPU parity test failed'}
} finally {
    $env:Path=$InitialPath
    Pop-Location
}
