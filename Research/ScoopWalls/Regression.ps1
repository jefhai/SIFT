# Headless D3D11 regression of the actual scene kernels and optional full beds.
param(
    [string]$Assets="$PSScriptRoot/../../Assets/StreamingAssets/Approaches",
    [string]$Compiler='clang++.exe',
    [string]$OutputDirectory="$PSScriptRoot/../../Checks/Scoop-$([guid]::NewGuid().ToString('N'))",
    [switch]$Loaded
)
$ErrorActionPreference='Stop'
$Assets=(Resolve-Path -LiteralPath $Assets).Path
$Compiler=(Get-Command $Compiler -CommandType Application).Source
$dest=(New-Item -ItemType Directory -Path $OutputDirectory).FullName
function Invoke-ScoopProbe([string]$Name,[string[]]$Options){
    & $Compiler -std=c++17 -static -Wall -Wextra -O3 "$PSScriptRoot/$Name.cpp" -o "$dest/$Name.exe" -ld3d11
    if($LASTEXITCODE){throw "$Name failed to build"}
    & "$dest/$Name.exe" $Assets @Options
    if($LASTEXITCODE){throw "$Name failed"}
}
# TRACE remains a read-only historical control. No acceptance target applies to it.
Invoke-ScoopProbe 'Single' @("$dest/one.csv","$dest/fall.csv")
Invoke-ScoopProbe 'Pair' @("$dest/pair.csv")
Invoke-ScoopProbe 'Height' @("$dest/height.csv")
$tracks=Import-Csv "$dest/one.csv"
$pairs=Import-Csv "$dest/pair.csv"
$heights=@(Import-Csv "$dest/height.csv" | Where-Object model -eq '06-EXAMM-3')
foreach($scene in '02-Grain','03-EXAMM','04-EXAMM-2','06-EXAMM-3'){
    $cases=@($tracks | Where-Object model -eq $scene)
    $stack=@($pairs | Where-Object model -eq $scene)
    if($cases.Count -ne 25 -or $stack.Count -ne 2){throw "Missing controls for $scene"}
    foreach($row in $cases){
        if([double]$row.pitch_rad -gt .2){
            if([double]$row.seconds -eq 2.5 -and !([double]$row.world_dy_mm -lt -50)){
                throw "$scene grain stuck on steep release"
            }
        }elseif(!([math]::Abs([double]$row.world_dy_mm) -lt .01 -and
                    [math]::Abs([double]$row.local_dz_mm) -lt .01 -and
                    [math]::Abs([double]$row.x_mm - 54.5) -lt .01)){
            throw "$scene drift at pitch $($row.pitch_rad)"
        }
    }
    foreach($row in $stack){
        if(!([math]::Abs([double]$row.upper_dy_um) -lt .1 -and
             [math]::Abs([double]$row.upper_vy_mm_per_s) -lt .01)){throw "$scene support error at $($row.where)"}
    }
}
if($heights.Count -ne 378){throw 'Incomplete EXAMM - 3 gravity sweep'}
foreach($row in $heights){
    if(!([double]$row.ax_m_s2 -eq 0 -and [double]$row.az_m_s2 -eq 0 -and
        [math]::Abs([double]$row.ay_m_s2 + 9.80665*.9997) -lt .00001)){
        throw "Unexpected free fall at $($row.y_mm) mm"
    }
}
Write-Output 'PASS four solver rail and two-grain probes, 378 EXAMM - 3 gravity cases'
if($Loaded){
    Invoke-ScoopProbe 'Hold' @("$dest/legacy.csv",'12','2','4')
    & "$dest/Hold.exe" $Assets "$dest/graph.csv" 12 6 6
    if($LASTEXITCODE){throw 'EXAMM - 3 loaded test failed'}
    $all=Import-Csv -LiteralPath "$dest/legacy.csv","$dest/graph.csv"
    foreach($model in 'Grain','EXAMM','EXAMM2','EXAMM3'){
        $rim=@($all | Where-Object { $_.model -eq $model -and $_.zone -eq 'rim' })
        if(!$rim.Count){throw "No continuous rim tracks in $model"}
        foreach($row in $rim){
            # An individual collision can lift a grain. Detect systematic climb
            # by checking the mean separately from the diagnostic ranges.
            if([double]::IsNaN([double]$row.world_dy_mm) -or [double]::IsInfinity([double]$row.world_dy_mm)){throw 'Nonfinite height'}
        }
        $mean=($rim | Measure-Object -Property world_dy_mm -Average).Average
        if($mean -gt .05){throw "$model mean rim climb $mean mm"}
        Write-Output "$model $($rim.Count) tracks, mean height change $mean mm"
    }
}
Write-Output "PASS $dest"
