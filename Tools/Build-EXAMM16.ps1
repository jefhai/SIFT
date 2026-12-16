param([string]$Compiler='clang++.exe')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/19-EXAMM-16"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/19-EXAMM-16"
$temp="$root/Temp/EXAMM16"
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force | Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM16.cpp -ld3d11 -o "$temp/EXAMM16.dll"
    if($LASTEXITCODE){throw 'EXAMM - 16 DLL build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'EXAMM - 16 compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 16 shader compilation failed'}
    foreach($file in 'EXAMM16.dll','IndexGrains.cso','StepGrains.cso','IndexEdges.cso','Message.cso','Finish.cso'){
        Copy-Item -LiteralPath "$temp/$file" -Destination "$out/$file" -Force
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
} finally {Pop-Location}
