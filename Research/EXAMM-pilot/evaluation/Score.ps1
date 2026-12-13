param(
    [string]$Compiler = "clang++.exe",
    [string]$Build = "$PSScriptRoot/../build",
    [string]$Exact = "$PSScriptRoot/../../exact"
)
$ErrorActionPreference = 'Stop'
$expected = 'F3366A4EAEEDE1006AE0CA282EAF5485B6056787A5630F85E1AC20D737DC626F'
if ((Get-FileHash -LiteralPath "$PSScriptRoot/../results/winner.bin").Hash -ne $expected) {
    throw 'This evaluation requires the original frozen candidate 950.'
}
$headers = (Resolve-Path -LiteralPath $Exact).Path
$libraries = (Resolve-Path -LiteralPath $Build).Path
$exe = Join-Path $env:TEMP 'sift-frozen-challenge.exe'
Push-Location -LiteralPath $PSScriptRoot
try {
    & $Compiler -std=gnu++20 -O3 -DNDEBUG -static -include ../WindowsCompat.h "-I$headers" ChallengeScore.cpp `
        '-Wl,--start-group' "$libraries/examm/libexamm_strategy.a" "$libraries/time_series/libexact_time_series.a" `
        "$libraries/common/libexact_common.a" "$libraries/weights/libexact_weights.a" "$libraries/rnn/libexamm_nn.a" `
        '-Wl,--end-group' -lpthread -o $exe
    if ($LASTEXITCODE) { throw 'Challenge scoring build failed.' }
    & $exe
    if ($LASTEXITCODE) { throw 'Challenge scoring failed.' }
} finally {
    Pop-Location
}
