param([string]$Compiler='clang++.exe',[string]$Build="$PSScriptRoot/../../../Checks/FitnessBuild",
      [string]$Exact="$PSScriptRoot/../../../Research/exact",[string]$CMake='cmake.exe')
$ErrorActionPreference='Stop'
$pilot=(Resolve-Path "$PSScriptRoot/../../../Research/EXAMM-pilot").Path
if(!(Test-Path -LiteralPath "$Build/libs/examm/libexamm_strategy.a")){
    & "$PSScriptRoot/../../03-EXAMM/ContactLab/fitness/Build.ps1" -Compiler $Compiler -CMake $CMake -Exact $Exact -Build $Build -LibrariesOnly
}
$Compiler=(Get-Command $Compiler -CommandType Application).Source
$buildPath=(Resolve-Path -LiteralPath $Build).Path
$lib="$buildPath/libs"
foreach($app in 'Search','Audit'){
    $target=if($app -eq 'Search'){'Student'}else{'StudentAudit'}
    & $Compiler -std=gnu++20 -O3 -DNDEBUG -static -include "$pilot/WindowsCompat.h" "-I$buildPath/derived" "$PSScriptRoot/$app.cpp" '-Wl,--start-group' "$lib/examm/libexamm_strategy.a" "$lib/time_series/libexact_time_series.a" "$lib/common/libexact_common.a" "$lib/weights/libexact_weights.a" "$lib/rnn/libexamm_nn.a" '-Wl,--end-group' -lpthread -ld3d11 -ld3dcompiler_47 -o "$buildPath/$target.exe"
    if($LASTEXITCODE){throw "$app compilation failed"}
}
