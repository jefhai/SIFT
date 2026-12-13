param(
    [string]$Compiler='clang++.exe',
    [string]$Archive="$PSScriptRoot/results",
    [string]$Build="$PSScriptRoot/../../../../Checks/FitnessBuild"
)
$ErrorActionPreference='Stop'
$Compiler=(Get-Command $Compiler).Source
$Archive=(Resolve-Path $Archive).Path
$Build=(New-Item -ItemType Directory -Path $Build -Force).FullName
$slope=@(Import-Csv "$Archive/summary.csv" | Where-Object mode -eq 'slope')
if(!$slope.Count){throw "No stiffness exports"}
$rows=@("run,fixture,case,diameter_mm,depth_mm,capacity_ratio,status,seconds,early_um,late_um,drift_nm,speed_mm_s,residual,error_rel,settled")
foreach($run in $slope){
    if($run.run -notmatch '^slope-[0-9]+$'){throw "Unexpected export"}
    $exe="$Build/Creep-$($run.seed).exe"
    & $Compiler -std=c++17 -O3 -static "-I$Archive/$($run.run)" "$PSScriptRoot/Creep.cpp" -o $exe
    if($LASTEXITCODE){throw "Header compilation failed"}
    if($rows.Count -eq 1){
        $rows+=& $exe analytic
        if($LASTEXITCODE){throw "Analytical control failed"}
    }
    $rows+=& $exe "stick-$($run.seed)"
    if($LASTEXITCODE){throw "Long hold test failed"}
}
if($rows.Count -ne (1+6*(1+$slope.Count))){throw "Missing results"}
$rows | Set-Content "$Archive/creep.csv" -Encoding ascii
$rows | ConvertFrom-Csv | Group-Object run,settled | Select-Object Name,Count
