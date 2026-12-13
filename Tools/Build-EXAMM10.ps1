param([string]$Compiler='clang++.exe')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/13-EXAMM-10"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/13-EXAMM-10"
$temp="$root/Temp/EXAMM10"
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM10.cpp -ld3d11 -o "$temp/EXAMM10.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 10 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 10 shader compilation failed'}
    Copy-Item -LiteralPath "$temp/EXAMM10.dll" -Destination "$out/EXAMM10.dll" -Force
    foreach($arm in 'Hybrid','DEM','MPM'){
        New-Item -ItemType Directory -Path "$out/$arm" -Force|Out-Null
        foreach($f in 'IndexGrains.cso','StepGrains.cso','IndexEdges.cso','Message.cso','Finish.cso'){
            Copy-Item -LiteralPath "$temp/$arm/$f" -Destination "$out/$arm/$f" -Force
        }
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
} finally {Pop-Location}
