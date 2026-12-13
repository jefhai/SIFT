param([string]$Compiler='clang++.exe',[string]$Build="$PSScriptRoot/../../../Checks/SandGPU",[switch]$Control)
$ErrorActionPreference='Stop'
$folder=(New-Item -ItemType Directory -Force -Path $Build).FullName
$meta=Get-Content "$PSScriptRoot/Evolution/Winners/Aware.json" -Raw|ConvertFrom-Json
if((Get-FileHash "$PSScriptRoot/Evolution/Winners/Genome.hlsl").Hash -ne $meta.shader){throw 'Unexpected EXAMM weights'}
$cc=(Get-Command -CommandType Application $Compiler).Source
Push-Location $PSScriptRoot
try {
    $flags=@('-std=c++20','-O3','-static','-Wall','-Wextra','-Wl,--threads=1')
    & $cc @flags CompileSand.cpp -ld3dcompiler_47 -o "$folder/CompileSand.exe"
    if($LASTEXITCODE){throw 'Failed to build the shader compiler'}
    if($Control){
        & "$folder/CompileSand.exe" $folder control
    }else{
        & "$folder/CompileSand.exe" $folder
    }
    if($LASTEXITCODE){throw 'Shader compilation failed'}
    & $cc @flags SandGPU.cpp -ld3d11 -o "$folder/SandGPU.exe"
    if($LASTEXITCODE){throw 'Failed to build the Sand host'}
} finally {Pop-Location}
