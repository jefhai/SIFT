param([string]$Compiler='clang++.exe',[Parameter(Mandatory)][string]$Out)
$ErrorActionPreference='Stop'
$bin=(New-Item -ItemType Directory -Path $Out -Force).FullName
$cc=(Get-Command -CommandType Application $Compiler).Source
function Invoke-SandBuild([string[]]$Options) {
    & $cc -std=c++20 -O3 -static @Options
    if($LASTEXITCODE){throw 'Sand build failed'}
}
Push-Location "$PSScriptRoot/../../09-EXAMM-6"
try{
    Invoke-SandBuild @('CompileSand.cpp','-ld3dcompiler_47','-o',"$bin/CompileMPM.exe")
    & "$bin/CompileMPM.exe" $bin unit
    if($LASTEXITCODE){throw 'Unit response MPM shader build failed'}
}finally{Pop-Location}
Push-Location $PSScriptRoot
try{
    Invoke-SandBuild @('Compile.cpp','-ld3dcompiler_47','-o',"$bin/CompileNetwork.exe")
    & "$bin/CompileNetwork.exe" $bin
    if($LASTEXITCODE){throw 'Sand inference shader build failed'}
    Invoke-SandBuild @('Measure.cpp','-ld3d11','-o',"$bin/Mpm.exe")
    Invoke-SandBuild @('-DNETWORK','Measure.cpp','-ld3d11','-o',"$bin/Network.exe")
    Invoke-SandBuild @('Paired.cpp','-ld3d11','-o',"$bin/Paired.exe")
}finally{Pop-Location}
