param([string]$Compiler='clang++.exe')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/16-EXAMM-13"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/16-EXAMM-13"
$temp="$root/Temp/EXAMM13"
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM13.cpp -ld3d11 -o "$temp/EXAMM13.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 13 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 13 shader compilation failed'}
    Copy-Item -LiteralPath "$temp/EXAMM13.dll" -Destination "$out/EXAMM13.dll" -Force
    foreach($f in 'IndexGrains.cso','StepGrains.cso','IndexEdges.cso','Message.cso','Finish.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
} finally {Pop-Location}
& "$PSScriptRoot/Build-Impact13.ps1" -Compiler $cc
