param(
    [string]$Results,
    [string]$WebRoot=$env:SIFT_WEB,
    [string]$Python,
    [switch]$ReportOnly,
    [switch]$IncludeWindows
)
$ErrorActionPreference='Stop'
if(!$Python){$Python="python.exe"}
if(!$Results){
    $Results=if($ReportOnly){"$PSScriptRoot/Results"}else{Join-Path $env:TEMP ("SIFT-Bench-"+(Get-Date -Format 'yyyyMMdd-HHmmss'))}
}
if($ReportOnly){
    & $Python -B "$PSScriptRoot/Bench/run.py" $Results --report-only
}else{
    if(!$WebRoot){$WebRoot="$PSScriptRoot/../../../SiftWeb/public"}
    if(!(Test-Path -LiteralPath "$WebRoot/solver/auger18.wgsl")){throw 'Set -WebRoot to the local SiftWeb/public directory.'}
    if(!$env:PLAYWRIGHT_MODULE){
        $module=node -p "require.resolve('playwright')"
        if($LASTEXITCODE){throw 'Install Playwright or set PLAYWRIGHT_MODULE.'}
        $env:PLAYWRIGHT_MODULE=$module
    }
    & $Python -B "$PSScriptRoot/Bench/run.py" $Results --web $WebRoot

}
if($LASTEXITCODE){throw "Benchmark failed or EXAMM-18 missed a limit. Check $Results."}
if($IncludeWindows -and !$ReportOnly){
    & "$PSScriptRoot/Bench/Windows.ps1" -Results $Results
    & $Python -B "$PSScriptRoot/Bench/run.py" $Results --report-only
    if($LASTEXITCODE){throw 'Invalid combined benchmark'}
}
Write-Output (Join-Path $Results 'Report.md')
