param([string]$Compiler='clang++.exe')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/12-EXAMM-9"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/12-EXAMM-9"
$temp="$root/Temp/EXAMM9"
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM9.cpp -ld3d11 -o "$temp/EXAMM9.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 9 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 9 shader compilation failed'}
    foreach($f in 'EXAMM9.dll','IndexGrains.cso','StepGrains.cso','IndexEdges.cso','Message.cso','Finish.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
} finally {Pop-Location}
