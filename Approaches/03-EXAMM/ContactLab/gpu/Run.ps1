param([string]$Compiler='clang++.exe')
$ErrorActionPreference='Stop'
$work=Join-Path $PSScriptRoot '../../../../Checks/ContactReplay'
New-Item -ItemType Directory -Force -Path $work | Out-Null
$work=(Resolve-Path -LiteralPath $work).Path
Push-Location $PSScriptRoot
try {
    & node Export.cjs $work
    if($LASTEXITCODE){throw 'Shader generation failed'}
    & $Compiler -std=c++17 -O3 -static Replay.cpp -o "$work/Replay.exe" -ld3d11 -ld3dcompiler_47
    if($LASTEXITCODE){throw 'Replay compilation failed'}
    & "$work/Replay.exe" ../reference/data $work gpu.csv | Tee-Object -FilePath timing.txt
    if($LASTEXITCODE){throw 'D3D11 replay failed'}
    & node Verify.cjs
    if($LASTEXITCODE){throw 'Replay verification failed'}
} finally {Pop-Location}
