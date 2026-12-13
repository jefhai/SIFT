param([string]$Compiler='clang++.exe',[switch]$Check)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent $PSScriptRoot
$source="$project/Approaches/07-EXAMM-4"
$assets="$project/Assets/StreamingAssets/Approaches"
$out="$assets/07-EXAMM-4"
$temp="$project/Temp/SiftTools"
New-Item -ItemType Directory -Force -Path $temp,$out | Out-Null
$winner=Get-Content -LiteralPath "$source/Evolution/Winners/02-Small/winner.json" -Raw | ConvertFrom-Json
if($winner.state_words -notin @(1,2)){throw 'This cache has two floats per contact for learned state.'}
if($winner.sha256 -ne (Get-FileHash "$source/Evolution/Winners/02-Small/winner.bin").Hash){throw 'Student checkpoint mismatch'}
if((Get-FileHash "$source/Evolution/Winners/02-Small/Genome.hlsl").Hash -ne (Get-FileHash "$source/Evolution/Results/02-Small.hlsl").Hash){throw 'The deployment shader differs from the audited export.'}
Copy-Item -LiteralPath "$assets/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
Push-Location $source
try{
    & $Compiler -std=c++17 -O3 -static -Wall -Wextra -shared EXAMM4.cpp -o "$out/EXAMM4.dll" -ld3d11
    if($LASTEXITCODE){throw 'EXAMM - 4 host build failed'}
    # The existing five-entry compiler reads the current directory. No older scenes are rebuilt.
    & $Compiler -std=c++17 -O3 -static -Wall -Wextra ../04-EXAMM-2/Compile.cpp -ld3dcompiler_47 -o "$temp/EXAMM4-compile.exe"
    if($LASTEXITCODE){throw 'Compiler build failed'}
    & "$temp/EXAMM4-compile.exe" $out | Out-Null
    if($LASTEXITCODE){throw 'EXAMM - 4 shader compilation failed'}
    Write-Output "Built EXAMM - 4. Genome $($winner.id) with $($winner.parameters) parameters."
}finally{Pop-Location}
if($Check){
    $results="$project/Checks/EXAMM4-$([guid]::NewGuid().ToString('N'))"
    & "$source/Check/Run.ps1" -Results $results -Compiler $Compiler
}
