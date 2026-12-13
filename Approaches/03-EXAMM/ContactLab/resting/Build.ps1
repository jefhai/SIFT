param(
    [string]$Compiler="clang++.exe",
    [string]$CMake="cmake.exe",
    [string]$Exact="$PSScriptRoot/../../../../Research/exact",
    [string]$Build="$PSScriptRoot/../../../../Checks/FitnessBuild",
    [ValidateSet('All','Search','Audit')][string]$Target='All'
)
$ErrorActionPreference='Stop'
if(!(Test-Path -LiteralPath "$Build/libs/examm/libexamm_strategy.a")){
    & "$PSScriptRoot/../fitness/Build.ps1" -Compiler $Compiler -CMake $CMake -Exact $Exact -Build $Build -LibrariesOnly
}
$pilot=(Resolve-Path "$PSScriptRoot/../../../../Research/EXAMM-pilot").Path
$Compiler=(Get-Command $Compiler).Source
$env:Path=(Split-Path $Compiler -Parent)+';'+$env:Path
$Build=(Resolve-Path -LiteralPath $Build).Path
$src="$Build/derived"
$lib="$Build/libs"
if(!(Test-Path "$Build/NetworkTest.exe")){
    & "$PSScriptRoot/../fitness/Build.ps1" -Compiler $Compiler -CMake $CMake -Exact $Exact -Build $Build -Reuse -AuditOnly
}
$apps=if($Target -eq 'All'){'Search','Audit'}else{$Target}
foreach($app in $apps){
    $name="Rest$app"
    & $Compiler -std=gnu++20 -O3 -DNDEBUG -static -include "$pilot/WindowsCompat.h" "-I$src" "$PSScriptRoot/$app.cpp" '-Wl,--start-group' "$lib/examm/libexamm_strategy.a" "$lib/time_series/libexact_time_series.a" "$lib/common/libexact_common.a" "$lib/weights/libexact_weights.a" "$lib/rnn/libexamm_nn.a" '-Wl,--end-group' -lpthread -ld3d11 -ld3dcompiler_47 -o "$Build/$name.exe"
    if($LASTEXITCODE){throw "$name compilation failed"}
}
