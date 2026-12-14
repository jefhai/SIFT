param([Parameter(Mandatory)][string]$Out,[string]$Compiler='clang++.exe',[string]$Python='python.exe')
$ErrorActionPreference='Stop'
$bin=(New-Item -ItemType Directory -Path $Out -Force).FullName
$cc=(Get-Command -CommandType Application $Compiler).Source
Push-Location $PSScriptRoot
try{
    & $Python -B Emit.py
    if($LASTEXITCODE){throw 'EXAMM graph export failed'}
    & $cc -std=c++20 -O3 -static Compile.cpp -o "$bin/Compile.exe" -ld3dcompiler_47
    if($LASTEXITCODE){throw 'Shader compiler build failed'}
    & "$bin/Compile.exe" $bin
    if($LASTEXITCODE){throw 'Compute shader compilation failed'}
    & $cc -std=c++20 -O3 -static Runner.cpp -ld3d11 -o "$bin/Runner.exe"
    if($LASTEXITCODE){throw 'D3D11 runner build failed'}
}finally{Pop-Location}
