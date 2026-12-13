param([string]$Compiler='clang++.exe')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/11-EXAMM-8"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/11-EXAMM-8"
$temp="$root/Temp/EXAMM8"
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM8.cpp -ld3d11 -o "$temp/EXAMM8.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 8 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 8 shader compilation failed'}
    foreach($f in 'EXAMM8.dll','IndexGrains.cso','StepGrains.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
} finally {Pop-Location}
