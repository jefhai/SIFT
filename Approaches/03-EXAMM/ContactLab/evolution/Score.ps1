param(
    [string]$Compiler = "clang++.exe",
    [string]$Build = "$PSScriptRoot/../../../../Research/EXAMM-pilot/build",
    [string]$Exact = "$PSScriptRoot/../../../../Research/exact",
    [string]$Run = "$PSScriptRoot"
)
$ErrorActionPreference='Stop'
$headers=(Resolve-Path -LiteralPath $Exact).Path
$libraries=(Resolve-Path -LiteralPath $Build).Path
$output=(Resolve-Path -LiteralPath $Run).Path
$exe=Join-Path $output 'score-contact.exe'
$chosen=Import-Csv -LiteralPath "$output/summary.csv" | Sort-Object { [double]::Parse($_.validation_mse,[Globalization.CultureInfo]::InvariantCulture) } | Select-Object -First 1
if((Get-FileHash -LiteralPath "$output/winner.bin").Hash -ne $chosen.sha256) {
    throw "Winner hash differs from the lowest-validation-MSE trial."
}
foreach($item in (Import-Csv -LiteralPath "$output/inputs.csv")) {
    if ((Get-FileHash -LiteralPath (Join-Path "$PSScriptRoot/../reference/data" $item.file)).Hash -ne $item.sha256) {
        throw "A training or validation file has changed: $($item.file)"
    }
}
Push-Location -LiteralPath $PSScriptRoot
try {
    & node generate.cjs $output
    if ($LASTEXITCODE) {throw 'Header generation failed'}
    & $Compiler -std=gnu++20 -O3 -DNDEBUG -static -include ../../../../Research/EXAMM-pilot/WindowsCompat.h "-I$output" "-I$headers" Score.cpp `
        '-Wl,--start-group' "$libraries/examm/libexamm_strategy.a" "$libraries/time_series/libexact_time_series.a" `
        "$libraries/common/libexact_common.a" "$libraries/weights/libexact_weights.a" "$libraries/rnn/libexamm_nn.a" `
        '-Wl,--end-group' -lpthread -o $exe
    if ($LASTEXITCODE) {throw 'Scorer compilation failed'}
    & $exe $output | Tee-Object -FilePath "$output/report.txt"
    if ($LASTEXITCODE) {throw 'Scoring failed'}
} finally { Pop-Location }
