param(
    [Parameter(Mandatory=$true)][string]$Results,
    [string]$Player="$PSScriptRoot/../../../Play/Sift.exe"
)
$ErrorActionPreference='Stop'
$Player=(Resolve-Path -LiteralPath $Player).Path
$Results=[IO.Path]::GetFullPath($Results)
New-Item -ItemType Directory -Force $Results|Out-Null
if(Test-Path "$Results/windows.csv"){throw 'Choose a directory without an existing windows.csv.'}
$argsList='-force-d3d11 -screen-fullscreen 0 -screen-width 1366 -screen-height 768 -sift-compare -sift-pair-19 -sift-auger-check "'+$Results+'" -logFile "'+$Results+'/windows.log"'
$playerProcess=Start-Process -WindowStyle Hidden -FilePath $Player -ArgumentList $argsList -PassThru
if(!$playerProcess.WaitForExit(480000)){throw 'Timed out waiting for Windows SIFT.'}
if($playerProcess.ExitCode -or !(Select-String -Path "$Results/windows.log" -Pattern "SIFT AUGER BENCHMARK PASSED" -Quiet)){
    throw "D3D11 benchmark failed. See $Results/windows.log"
}
if(@(Select-String -Path "$Results/windows.log" -Pattern 'SIFT BENCH SEED OK').Count -ne 8){throw 'Incomplete initial grain audit'}
Import-Csv -LiteralPath "$Results/windows.csv"|Format-Table
