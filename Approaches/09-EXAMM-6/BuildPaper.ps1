param([string]$Compiler="clang++.exe",[string]$Build="$PSScriptRoot/../../../Checks/SurfacePaper")
$ErrorActionPreference='Stop'
$buildPath=(New-Item -ItemType Directory -Force -Path $Build).FullName
$weights="$PSScriptRoot/Evolution/Winners"
$meta=Get-Content -Raw "$weights/Aware.json"|ConvertFrom-Json
if((Get-FileHash "$weights/Genome.hlsl").Hash -ne $meta.shader){throw 'Unverified EXAMM export'}
$code=(Get-Content "$weights/Genome.hlsl" -Raw).Replace('inout float2 hidden','float2& hidden')
$code=[regex]::Replace($code,'(?<![\w.])(\d+\.\d*|\.\d+)([eE][-+]?\d+)?(?![\w.])','$1$2f')
$code|Set-Content -Encoding ascii "$buildPath/Frozen.inc"
$flags=@("-I$buildPath",'-std=c++20','-O3','-static','-Wl,--threads=1',"$PSScriptRoot/PaperSim.cpp")
& $Compiler @flags -o "$buildPath/Paper.exe"
if($LASTEXITCODE){throw 'Paper backend compilation failed'}
& $Compiler @flags '-DUNIT_RESPONSE' -o "$buildPath/Control.exe"
if($LASTEXITCODE){throw 'Control compilation failed'}
$grid=@("-I$buildPath",'-std=c++20','-O3','-march=native','-static','-Wl,--threads=1',"$PSScriptRoot/Continuum.cpp")
& $Compiler @grid -o "$buildPath/Continuum.exe"
if($LASTEXITCODE){throw 'Material point compilation failed'}
& $Compiler @grid '-DUNIT_RESPONSE' -o "$buildPath/ContinuumControl.exe"
if($LASTEXITCODE){throw 'Material point control compilation failed'}
