param(
    [Parameter(Mandatory)][string]$InputData,
    [Parameter(Mandatory)][string]$Work,
    [string]$Python='python.exe',
    [string]$Compiler='clang++.exe'
)
$ErrorActionPreference='Stop'
$data=(Resolve-Path -LiteralPath $InputData).Path
if(Test-Path -LiteralPath $Work){throw 'Use a fresh output directory for each measurement.'}
$folder=(New-Item -ItemType Directory -Path $Work).FullName
$bin=Join-Path $folder 'Bin'
$inputDir=Join-Path $folder 'Data'
$runs=(New-Item -ItemType Directory -Path "$folder/Runs").FullName
& $Python -B "$PSScriptRoot/Inputs.py" $data $inputDir
if($LASTEXITCODE){throw 'Input validation failed'}
& "$PSScriptRoot/Build.ps1" -Compiler $Compiler -Out $bin
foreach($d in 2,3){
    & "$bin/Mpm.exe" $inputDir "$runs/MPM$d.csv" MPM $d 0 5
    if($LASTEXITCODE){throw "MPM $d failed"}
}
foreach($d in 2,3){
    & "$bin/Network.exe" $inputDir "$runs/EXAMM13-$d.csv" EXAMM13 $d 0 5
    if($LASTEXITCODE){throw "EXAMM-13 $d failed"}
}
& "$bin/Paired.exe" $inputDir "$runs/Paired.csv"
if($LASTEXITCODE){throw 'Paired run failed'}
& "$bin/Paired.exe" $inputDir "$runs/Warm.csv" --warm
if($LASTEXITCODE){throw 'Warmed paired run failed'}
& $Python -B "$PSScriptRoot/Report.py" $runs "$folder/Results"
if($LASTEXITCODE){throw 'Invalid measurements'}
Write-Output "Wrote $folder/Results/Report.md"
