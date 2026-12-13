param(
    [string]$Build = "$PSScriptRoot/build",
    [string]$Data = "$PSScriptRoot/data",
    [string]$Results = "$PSScriptRoot/runs/$(Get-Date -Format yyyyMMdd-HHmmss)",
    [int]$Repeats = 3
)
$ErrorActionPreference = 'Stop'
if ($Repeats -lt 1) {throw "At least one trial is needed."}
if (Test-Path -LiteralPath $Results) {throw "Choose a fresh results directory."}
$search = (Resolve-Path -LiteralPath (Join-Path $Build 'search.exe')).Path
$probe = (Resolve-Path -LiteralPath (Join-Path $Build 'probe.exe')).Path
$raw = (Resolve-Path -LiteralPath $Data).Path
New-Item -ItemType Directory -Path $Results | Out-Null
Push-Location -LiteralPath $Results
try {
    & $probe prepare $raw scaled
    if ($LASTEXITCODE) {throw 'Data preparation failed'}
    $options = @(
        '--number_threads','4',
        '--training_filenames','scaled/train05.csv','scaled/train08.csv','scaled/train11.csv',
        'scaled/train13.csv','scaled/train16.csv','scaled/train18.csv','scaled/train21.csv','scaled/train23.csv',
        '--validation_filenames','scaled/valid09.csv','scaled/valid15.csv',
        '--time_offset','6','--normalize','none',
        '--input_parameter_names','slats','height','forward','pitch','vertical_speed','forward_speed','tilt_speed','held',
        '--output_parameter_names','held','--number_islands','3','--island_size','8','--max_genomes','1000',
        '--genome_size_log','0','--max_wallclock_seconds','60','--bp_iterations','12','--num_mutations','2',
        '--possible_node_types','simple','UGRNN','MGU','GRU','delta','LSTM',
        '--std_message_level','ERROR','--file_message_level','NONE'
    )
    $scores = foreach ($n in 1..$Repeats) {
        $trial = "search$n"
        $clock = [System.Diagnostics.Stopwatch]::StartNew()
        & $search @options --output_directory $trial | Out-Host
        if ($LASTEXITCODE) { throw "Search $n failed" }
        $clock.Stop()
        $fitness = Import-Csv "$trial/fitness_log.csv" | Select-Object -Last 1
        $model = Get-ChildItem -LiteralPath $trial -Filter 'global_best_genome_*.bin' | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
        if (!$model) { throw "No saved genome from $trial" }
        $lines = & $probe valid $raw $model.FullName "$trial/valid.csv"
        $lines | Set-Content "$trial/valid.txt"
        if ($LASTEXITCODE) { throw "Validation failed for $trial" }
        $score = ($lines | Where-Object {$_ -match '^score_MSE='}) -replace '^score_MSE=',''
        $mse = [double]::Parse($score,[Globalization.CultureInfo]::InvariantCulture)
        [pscustomobject]@{trial=$trial;seconds=$clock.Elapsed.TotalSeconds;inserted=$fitness.'Inserted Genomes';model=$model.Name;validation_mse=$mse}
    }
    $scores | Export-Csv 'summary.csv' -NoTypeInformation
    $scores | Format-Table
    $winner = $scores | Sort-Object validation_mse | Select-Object -First 1
    Copy-Item -LiteralPath (Join-Path $winner.trial $winner.model) -Destination winner.bin
    # Test trajectories are opened only after the winner has been chosen.
    & $probe test $raw winner.bin test.csv | Tee-Object -FilePath 'test.txt'
    if ($LASTEXITCODE) {throw 'Test prediction failed'}
} finally {
    Pop-Location
}
