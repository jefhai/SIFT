param([string]$Compiler='clang++.exe',[string]$Work='')
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/17-EXAMM-14"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/17-EXAMM-14"
if(!$Work){$Work="$root/Temp/EXAMM14"}
$temp=(New-Item -ItemType Directory -Path $Work -Force).FullName
$cc=(Get-Command -CommandType Application $Compiler).Source
$bed=Get-Item -LiteralPath "$payload/02-Grain/Bed.bin"
if($bed.Length -ne 1850398*16){throw 'Unexpected Grain reference bed size'}
Push-Location $src
try {
    $flags=@('-std=c++20','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM14.cpp -ld3d11 -o "$temp/EXAMM14.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 14 build failed'}
    & $cc @flags -DSIFT_INTERACTIVE -shared EXAMM14.cpp -ld3d11 -o "$temp/Impact14.dll"
    if($LASTEXITCODE){throw 'Interactive EXAMM - 14 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 14 shader compilation failed'}
    New-Item -ItemType Directory -Force -Path $out|Out-Null
    foreach($f in 'EXAMM14.dll','Impact14.dll','IndexGrains.cso','StepGrains.cso','IndexEdges.cso','Message.cso','Finish.cso',
                  'BallBegin.cso','BallStepGrains.cso','BallMessage.cso','BallFinish.cso','BallEnd.cso','BallDisplay.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
    Copy-Item -LiteralPath $bed.FullName -Destination "$out/Bed.bin" -Force
    Write-Output 'EXAMM - 14 built with scoop and interactive DLLs'
} finally {Pop-Location}
