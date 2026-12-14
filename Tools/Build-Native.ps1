param(
    [string]$Compiler = "clang++.exe",
    [switch]$Repack,
    [switch]$Check
)
$ErrorActionPreference="Stop"
$project = Split-Path $PSScriptRoot -Parent
$output = Join-Path $project "Assets/StreamingAssets/Approaches"
$temp = Join-Path $project "Temp/SiftTools"
New-Item -ItemType Directory -Force -Path $temp, "$output/01-Talus","$output/02-Grain" | Out-Null
function Invoke-SiftCompiler {
    & $Compiler -std=c++17 -static -O3 -Wall @args
    if ($LASTEXITCODE -ne 0) {throw "Compilation failed"}
}
Push-Location "$project/Approaches"
try {
    Invoke-SiftCompiler -shared 01-Talus/Talus.cpp -o "$output/01-Talus/Talus.dll"
    Set-Location 02-Grain
    Invoke-SiftCompiler -shared Grain.cpp -o "$output/02-Grain/Grain.dll" -ld3d11
    $dest = "$output/02-Grain"
    $newestKernel=(Get-Item Contacts.hlsl,../Scoop.hlsl | Sort-Object LastWriteTime -Descending | Select-Object -First 1).LastWriteTime
    if($Repack -or $Check -or !(Test-Path "$dest/Bed.bin") -or !(Test-Path "$dest/Solve.cso") -or $newestKernel -gt (Get-Item "$dest/Solve.cso").LastWriteTime){
        Invoke-SiftCompiler -DSIFT_BAKE Grain.cpp -o "$temp/Bake.exe" -ld3d11 -ld3dcompiler_47
        if($Repack -or !(Test-Path "$dest/Bed.bin")){
            & "$temp/Bake.exe" $dest
        } else {
            & "$temp/Bake.exe" $dest check
        }
        if($LASTEXITCODE -ne 0){throw "Grain simulation check failed"}
    }
} finally {Pop-Location}
& "$PSScriptRoot/Build-EXAMM.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-EXAMM2.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-Graph.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-EXAMM4.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-EXAMM5.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-EXAMM6.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-EXAMM7.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-EXAMM8.ps1" -Compiler $Compiler
& "$PSScriptRoot/Build-EXAMM9.ps1" -Compiler $Compiler
& "$PSScriptRoot/Build-EXAMM10.ps1" -Compiler $Compiler
& "$PSScriptRoot/Build-EXAMM11.ps1" -Compiler $Compiler
& "$PSScriptRoot/Build-EXAMM12.ps1" -Compiler $Compiler
& "$PSScriptRoot/Build-EXAMM13.ps1" -Compiler $Compiler
& "$PSScriptRoot/Build-EXAMM14.ps1" -Compiler $Compiler
& "$PSScriptRoot/Build-TalusImpact.ps1" -Compiler $Compiler -Check:$Check
& "$PSScriptRoot/Build-Impact.ps1" -Compiler $Compiler -Check:$Check
