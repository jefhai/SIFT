param([string]$Compiler='clang++.exe',[string]$Work='', [switch]$Check)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/Impact"
$payload="$root/Assets/StreamingAssets/Approaches"
if(!$Work){$Work="$root/Temp/Impact"}
$bin=(New-Item -ItemType Directory -Path $Work -Force).FullName
$cc=(Get-Command -CommandType Application $Compiler).Source
$names=@('Grain','EXAMM','EXAMM2','TRACE','EXAMM3','EXAMM4','EXAMM5','EXAMM6','EXAMM7','EXAMM8','EXAMM9','EXAMM10','EXAMM11','EXAMM12')
Push-Location $src
try{
    $flags=@('-std=c++20','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$bin/CompileImpact.exe"
    if($LASTEXITCODE){throw "Cannot compile sphere kernel builder"}
    & "$bin/CompileImpact.exe" "$bin/ImpactKernels.h"
    if($LASTEXITCODE){throw 'Cannot compile sphere kernels'}
    foreach($i in 2..15){
        $scene=$names[$i-2]
        $filename=$scene+'Impact.dll'
        & $cc @flags "-DSIFT_SCENE=$i" "-I$bin" -shared Interactive.cpp -ld3d11 -o "$bin/$filename"
        if($LASTEXITCODE){throw "Cannot compile $scene sphere extension"}
        $folder=('{0:D2}-' -f $i)+($scene -replace 'EXAMM([0-9]+)$','EXAMM-$1')
        if(!(Test-Path -LiteralPath "$payload/$folder/$scene.dll")){throw "Build the base $scene scene first"}
        Copy-Item -LiteralPath "$bin/$filename" -Destination "$payload/$folder/$filename" -Force
        Write-Output "Built $folder/$filename"
    }
    if($Check){
        & $cc @flags -municode Check.cpp -ld3d11 -o "$bin/Verify.exe"
        if($LASTEXITCODE){throw 'Cannot compile impact regression test'}
        & "$bin/Verify.exe" $payload
        if($LASTEXITCODE){throw 'Impact regression test failed'}
    }
}finally{Pop-Location}
