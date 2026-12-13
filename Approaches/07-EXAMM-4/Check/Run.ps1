param(
    [Parameter(Mandatory)][string]$Results,
    [string]$Assets="$PSScriptRoot/../../../Assets/StreamingAssets/Approaches",
    [string]$Compiler='clang++.exe',
    [switch]$BaselineOnly,
    [switch]$Trace,
    [switch]$Reverse
)
$ErrorActionPreference='Stop'
$compilerPath=(Get-Command $Compiler -CommandType Application).Source
$root=(Resolve-Path -LiteralPath $Assets).Path
$build=(New-Item -ItemType Directory -Path "$PSScriptRoot/.build" -Force).FullName
$exe=Join-Path $build 'Check.exe'
$previousPath=$env:Path
try {
    $env:Path=(Split-Path -Parent $compilerPath)+';'+$previousPath
    & $compilerPath -std=c++17 -O3 -static -municode -Wall -Wextra "$PSScriptRoot/Check.cpp" -ld3d11 -o $exe
    if($LASTEXITCODE){throw 'Compilation failed'}
    $options=@($root,$Results)
    if(($Trace -and $BaselineOnly) -or ($Reverse -and !$Trace)){throw 'Use -Trace with optional -Reverse, or -BaselineOnly'}
    if($Trace){if($Reverse){$options+='--trace-reverse'}else{$options+='--trace'}}
    if($BaselineOnly){$options+='--baseline'}
    & $exe @options
    if($LASTEXITCODE){throw 'Scene comparison failed'}
    Import-Csv -LiteralPath (Join-Path $Results 'summary.csv') |
        Format-Table model,path,slats,mean_gpu_ms,lift_above75,reuse_pct,overflow,hold_rms_mm,dig_p99_um,end_p99_um
} finally {
    $env:Path=$previousPath
}
