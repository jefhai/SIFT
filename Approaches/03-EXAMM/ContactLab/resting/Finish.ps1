param(
    [Parameter(Mandatory=$true)][string]$Search,
    [Parameter(Mandatory=$true)][string]$Archive,
    [string]$Compiler="clang++.exe",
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
    foreach($i in 37..52){Copy-Item -LiteralPath "$Search/train$i.csv" -Destination $Archive}
    foreach($i in 9..12){Copy-Item -LiteralPath ("$Search/valid{0:D2}.csv" -f $i) -Destination $Archive}
    $runs=@((Import-Csv -LiteralPath "$Archive/summary.csv").run)
    foreach($run in $runs){
        if($run -notmatch '^(slope|direct)-[0-9]+$'){throw 'Unexpected run name'}
        $dir=(New-Item -ItemType Directory -Path "$Archive/$run").FullName
        Copy-Item -LiteralPath "$Search/$run/candidates.csv","$Search/$run/winner.bin" -Destination $dir
    }
    & node Verify.cjs $Archive --search-only
    if($LASTEXITCODE){throw 'Candidate audit failed'}
    foreach($run in $runs){
        & node ../evolution/generate.cjs "$Archive/$run"
        if($LASTEXITCODE){throw "Header export failed for $run"}
        if($run -like 'slope-*'){
            $file="$Archive/$run/Model.h"
            $header=[IO.File]::ReadAllText($file).Replace('Returns normalized normal and tangential force. Multiply both by 0.032 N.','First output encodes stiffness. Wrap with rest::Contact{model,true} or rest::Stick from Stick.h.')
            [IO.File]::WriteAllText($file,$header)
        }
    }
    & "$Build/NetworkTest.exe" $Archive | Set-Content "$Archive/parity.txt" -Encoding ascii
    if($LASTEXITCODE){throw 'Network parity failed'}
    & "$Build/RestAudit.exe" $lab $Archive @runs
    if($LASTEXITCODE){throw 'Evaluation failed'}
    & node Verify.cjs $Archive
    if($LASTEXITCODE){throw 'Result audit failed'}
    & "$PSScriptRoot/Creep.ps1" -Compiler $Compiler -Archive $Archive -Build $Build
    & node Report.cjs $Archive
    if($LASTEXITCODE){throw 'Comparison report failed'}
} finally {Pop-Location}
