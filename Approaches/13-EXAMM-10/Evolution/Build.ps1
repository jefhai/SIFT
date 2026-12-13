param([string]$Compiler='clang++.exe',[string]$Build="$PSScriptRoot/../../../Checks/FitnessBuild",
      [string]$Exact="$PSScriptRoot/../../../Research/exact",[string]$CMake='cmake.exe',
      [string]$Out="$PSScriptRoot/../../../Checks/Graph10Build")
$ErrorActionPreference='Stop'
$pilot=(Resolve-Path "$PSScriptRoot/../../../Research/EXAMM-pilot").Path
if(!(Test-Path -LiteralPath "$Build/libs/examm/libexamm_strategy.a")){
    & "$PSScriptRoot/../../03-EXAMM/ContactLab/fitness/Build.ps1" -Compiler $Compiler -CMake $CMake -Exact $Exact -Build $Build -LibrariesOnly
}
$Compiler=(Get-Command $Compiler -CommandType Application).Source
$buildPath=(Resolve-Path -LiteralPath $Build).Path
$lib="$buildPath/libs"
New-Item -ItemType Directory -Force $Out | Out-Null
& $Compiler -std=gnu++20 -O2 -DNDEBUG -static -include "$pilot/WindowsCompat.h" "-I$buildPath/derived" "$PSScriptRoot/Search.cpp" '-Wl,--start-group' "$lib/examm/libexamm_strategy.a" "$lib/time_series/libexact_time_series.a" "$lib/common/libexact_common.a" "$lib/weights/libexact_weights.a" "$lib/rnn/libexamm_nn.a" '-Wl,--end-group' -lpthread -o "$Out/Node.exe"
if($LASTEXITCODE){throw 'Node compilation failed'}
& $Compiler -std=gnu++20 -O3 -static -shared '-Wl,--threads=1' "$PSScriptRoot/Window.cpp" -o "$Out/Window.dll"
if($LASTEXITCODE){throw 'Window compilation failed'}
