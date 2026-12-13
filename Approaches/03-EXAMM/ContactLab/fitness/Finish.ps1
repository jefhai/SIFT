param(
    [Parameter(Mandatory=$true)][string]$Search,
    [Parameter(Mandatory=$true)][string]$Archive,
    [string]$Build="$PSScriptRoot/../../../../Checks/FitnessBuild"
)
$ErrorActionPreference='Stop'
$Search=(Resolve-Path -LiteralPath $Search).Path
$Build=(Resolve-Path -LiteralPath $Build).Path
# Use a new folder to preserve previous measurements, including GPU timestamps.
if(Test-Path -LiteralPath $Archive){throw 'Choose a fresh output directory'}
$Archive=(New-Item -ItemType Directory -Path $Archive).FullName
$lab=Split-Path $PSScriptRoot -Parent
Push-Location -LiteralPath $PSScriptRoot
try {
    foreach($file in 'settings.json','summary.csv','inputs.csv'){
        Copy-Item -LiteralPath "$Search/$file" -Destination $Archive
    }
    $runs=@((Import-Csv -LiteralPath "$Archive/summary.csv").run)
    foreach($run in $runs){
        if($run -notmatch '^(physics|force)-[0-9]+$'){throw 'Unexpected run name'}
        $dir=(New-Item -ItemType Directory -Path "$Archive/$run").FullName
        Copy-Item -LiteralPath "$Search/$run/candidates.csv","$Search/$run/winner.bin" -Destination $dir
    }
    & node Verify.cjs $Archive
    if($LASTEXITCODE){throw 'Candidate audit failed'}
    foreach($run in $runs){
        & node ../evolution/generate.cjs "$Archive/$run"
        if($LASTEXITCODE){throw "Header export failed for $run"}
    }
    & "$Build/TestPhysics.exe" | Set-Content "$Archive/regression.txt" -Encoding ascii
    if($LASTEXITCODE){throw 'Physics regression failed'}
    & "$Build/NetworkTest.exe" $Archive | Set-Content "$Archive/parity.txt" -Encoding ascii
    if($LASTEXITCODE){throw 'Network parity failed'}
    & "$Build/Audit.exe" $lab $Archive @runs
    if($LASTEXITCODE){throw 'Evaluation failed'}
    & "$Build/Sustained.exe" $Archive @runs
    if($LASTEXITCODE){throw 'Sustained load test failed'}
    & node Analyze.cjs $Archive
    if($LASTEXITCODE){throw 'Analysis failed'}
    & node Report.cjs $Archive
    if($LASTEXITCODE){throw 'Comparison report failed'}
} finally {Pop-Location}
