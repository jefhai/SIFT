[CmdletBinding(DefaultParameterSetName='Offline')]
param(
    [Parameter(ParameterSetName='Offline')][switch]$CompileOnly,
    [Parameter(Mandatory,ParameterSetName='Measure')][string]$Results,
    [Parameter(ParameterSetName='Measure')][ValidateRange(2,40)][int]$Repeats=2,
    [Parameter(ParameterSetName='Measure')][switch]$Smoke,
    [Parameter(ParameterSetName='Measure')][switch]$Screen,
    [Parameter(ParameterSetName='Measure')][switch]$Profile,
    [Parameter(ParameterSetName='Measure')][switch]$Probes,
    [string]$Assets="$PSScriptRoot/../../../Assets/StreamingAssets/Approaches",
    [string]$Compiler='clang++.exe',
    [string]$Build="$PSScriptRoot/.build"
)
$ErrorActionPreference='Stop'
if(($Smoke -and $Profile) -or ($Screen -and ($Smoke -or $Profile))){throw 'Choose only one of Smoke, Screen or Profile.'}
if($Repeats % 2){throw 'Repeats must be even to balance order.'}
$cc=(Get-Command $Compiler -CommandType Application).Source
$buildPath=(New-Item -ItemType Directory -Force -Path $Build).FullName
$check=Join-Path $buildPath 'Check.exe'
$probe=Join-Path $buildPath 'Probes.exe'
$originalPath=$env:Path
try {
    $env:Path=(Split-Path $cc -Parent)+';'+$originalPath
    & $cc -std=c++17 -O2 -static -municode -Wall -Wextra '-Wl,--threads=1' "$PSScriptRoot/Check.cpp" -ld3d11 -o $check
    if($LASTEXITCODE){throw 'Benchmark host compilation failed'}
    & $check --self-test
    if($LASTEXITCODE){throw 'CPU geometry or trial schedule check failed'}
    & node "$PSScriptRoot/Test.cjs"
    if($LASTEXITCODE){throw 'Scoring regression failed'}
    if($Probes -or !$Results){
        & $cc -std=c++17 -O2 -static -Wall -Wextra '-Wl,--threads=1' "$PSScriptRoot/Probes.cpp" -ld3d11 -o $probe
        if($LASTEXITCODE){throw 'Probe compilation failed'}
    }
    if(!$Results){return}
    if(Test-Path -LiteralPath $Results){throw 'Choose a new output directory.'}
    $mode=if($Smoke){'smoke'}elseif($Screen){'screen'}elseif($Profile){'profile'}else{'full'}
    $root=(Resolve-Path -LiteralPath $Assets).Path
    $models=if($Smoke){@('10-EXAMM-7')}else{@('05-TRACE','09-EXAMM-6','10-EXAMM-7')}
    $files=foreach($model in $models){
        Get-ChildItem -LiteralPath "$root/$model" -File | Where-Object {$_.Extension -in '.bin','.dll','.cso'}
    }
    $before=$files | Get-FileHash -Algorithm SHA256
    & $check $root $Results $Repeats $mode
    if($LASTEXITCODE){throw 'Hardware benchmark failed'}
    $before | Select-Object Algorithm,Hash,@{Name='Path';Expression={$_.Path.Substring($root.TrimEnd('\').Length+1).Replace('\','/')}} |
        Export-Csv -LiteralPath "$Results/assets.csv" -NoTypeInformation
    if($Probes){
        & $probe "$root/10-EXAMM-7" | Set-Content -LiteralPath "$Results/probes.txt" -Encoding ascii
        if($LASTEXITCODE){throw 'Free fall or static rail regression failed'}
    }
    $after=$files | Get-FileHash -Algorithm SHA256
    if(Compare-Object $before $after -Property Path,Hash){throw 'Scene files changed during measurement'}
    if($Screen){
        & node "$PSScriptRoot/Screen.cjs" $Results
        if($LASTEXITCODE){throw 'Screen validation failed'}
    }elseif(!$Smoke){
        & node "$PSScriptRoot/Score.cjs" $Results
        if($LASTEXITCODE){throw 'Report validation failed'}
        & node "$PSScriptRoot/Report.cjs" $Results
        if($LASTEXITCODE){throw 'Interactive comparison failed'}
    }
} finally {
    $env:Path=$originalPath
}
