param([string]$Compiler='clang++.exe')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/16-EXAMM-13"
$out="$root/Assets/StreamingAssets/Approaches/16-EXAMM-13"
$temp="$root/Temp/Impact13"
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-DSIFT_INTERACTIVE','-std=c++20','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM13.cpp -ld3d11 -o "$temp/Impact13.dll"
    if($LASTEXITCODE){throw 'Interactive runtime build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Interactive compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'Sphere shader build failed'}
    foreach($f in 'Impact13.dll','BallBegin.cso','BallStepGrains.cso','BallMessage.cso','BallFinish.cso','BallEnd.cso','BallDisplay.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
} finally {Pop-Location}
