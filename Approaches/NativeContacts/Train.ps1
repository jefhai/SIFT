# One CPU-only search from a clean EXACT revision. Never touches runtime shaders.
param(
    [Parameter(Mandatory=$true)][string]$Run,
    [string]$Bulk,
    [string]$Python="python.exe",
    [string]$Compiler="clang++.exe",
    [string]$CMake="cmake.exe",
    [string]$Exact="$PSScriptRoot/../../Research/exact"
)
$ErrorActionPreference="Stop"
$Run=[IO.Path]::GetFullPath($Run)
if(Test-Path -LiteralPath $Run){throw "Choose a new run directory to preserve previous results."}
$Exact=(Resolve-Path -LiteralPath $Exact).Path
$head=git -C $Exact rev-parse HEAD
if($LASTEXITCODE -or $head -ne '16c19994e5cab1869fd50ec7b2a78edc62af8b32'){throw "Expected EXACT 16c19994."}
$changes=git -C $Exact status --porcelain
if($LASTEXITCODE -or $changes){throw "Use a clean EXACT checkout."}
$Python=(Get-Command $Python).Source
$Compiler=(Get-Command $Compiler).Source
$CMake=(Get-Command $CMake).Source
$env:Path=(Split-Path $Compiler -Parent)+';'+$env:Path
if($env:SIFT_ROLLOUT16){throw "Unset SIFT_ROLLOUT16 before starting."}
function Invoke-ContactStage([string]$ScriptPath,[string[]]$Parameters){
    & $Python -B $ScriptPath @Parameters
    if($LASTEXITCODE){throw "CPU stage failed at $ScriptPath"}
}
New-Item -ItemType Directory -Path $Run | Out-Null
if(!$Bulk){
    $Bulk="$Run/bulk.npz"
    Invoke-ContactStage "$PSScriptRoot/../20-EXAMM-17/Data/bulk.py" @($Bulk)
}
$Bulk=(Resolve-Path -LiteralPath $Bulk).Path
Invoke-ContactStage "$PSScriptRoot/prepare.py" @("$Run/data",$Bulk)
& "$PSScriptRoot/../03-EXAMM/ContactLab/fitness/Build.ps1" -Exact $Exact -Build "$Run/engine" -Compiler $Compiler -CMake $CMake -LibrariesOnly
if($LASTEXITCODE){throw "EXACT library build failed"}
Invoke-ContactStage "$PSScriptRoot/build.py" @($Run,$Compiler)
Invoke-ContactStage "$PSScriptRoot/run.py" @($Run)
Invoke-ContactStage "$PSScriptRoot/impact.py" @($Run)
Write-Output "CPU study complete. Validation rankings and genomes are in $Run."

