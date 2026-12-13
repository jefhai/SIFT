# Run from this folder after building the native scenes.
# ./Smoke.ps1 -Steps 224 -AlsoLegacy
# ./Smoke.ps1 -Stroke -AlsoLegacy   # Fixed 184-frame player check + 60-frame hold
[CmdletBinding(DefaultParameterSetName='Current')]
param(
    [string]$Compiler='clang++.exe',
    [string]$Approaches="$PSScriptRoot/../../Assets/StreamingAssets/Approaches",
    [string]$Build="$PSScriptRoot/../../Checks/EXAMM2-Smoke",
    [ValidateRange(96,4096)][int]$Steps=224,
    [switch]$Stroke,
    [Parameter(ParameterSetName='Current')][switch]$AlsoLegacy,
    [Parameter(ParameterSetName='Legacy')][switch]$LegacyOnly
)
$ErrorActionPreference='Stop'
$Compiler=(Get-Command $Compiler -CommandType Application).Source
$Approaches=(Resolve-Path -LiteralPath $Approaches).Path
$Exe=Join-Path (New-Item -ItemType Directory -Path $Build -Force).FullName 'Smoke.exe'
$Mode=if($LegacyOnly){'legacy'}elseif($AlsoLegacy){'both'}else{'new'}
$InitialPath=$env:Path
try {
    $env:Path=(Split-Path -Parent $Compiler)+';'+$InitialPath
    & $Compiler -std=c++17 -O3 -Wall -Wextra -static -municode "$PSScriptRoot/Smoke.cpp" -ld3d11 -o $Exe
    if($LASTEXITCODE){throw 'Smoke.cpp compilation failed'}
    if($Stroke){ & $Exe $Approaches $Steps $Mode stroke }
    else { & $Exe $Approaches $Steps $Mode }
    if($LASTEXITCODE){throw 'Native scene smoke test failed'}
} finally {$env:Path=$InitialPath}
