param([string]$Compiler='clang++.exe',[switch]$Check,[switch]$Hardware)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/10-EXAMM-7"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/10-EXAMM-7"
$temp="$root/Temp/EXAMM7"
$fit=Get-Content "$src/Data/fit.json" -Raw|ConvertFrom-Json
if((Get-FileHash "$src/Evolution/Pair.h").Hash -ne $fit.decoder -or (Get-FileHash "$src/Context.h").Hash -ne $fit.context){throw 'Pair and pooling model mismatch'}
$export=Get-Content "$src/Models.json" -Raw|ConvertFrom-Json
foreach($item in $export){
    if((Get-FileHash "$src/$($item.path)").Hash -ne $item.sha256){throw "Changed inference file $($item.path)"}
}
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM7.cpp -ld3d11 -o "$temp/EXAMM7.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 7 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 7 HLSL build failed'}
    if($Check){
        & $cc @flags Software.cpp -ld3d11 -o "$temp/Software.exe"
        if($LASTEXITCODE){throw 'CPU smoke build failed'}
        & "$temp/Software.exe" $temp
        if($LASTEXITCODE){throw 'CPU kernel check failed'}
    }
    foreach($f in 'EXAMM7.dll','Predict.cso','LocalPredict.cso','Gather.cso','Solve.cso','Observe.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
    Write-Output "Built EXAMM - 7 with learned particle and wall responses, gravity and message weights."
} finally {Pop-Location}
if($Hardware){
    $results="$root/Checks/EXAMM7-$([guid]::NewGuid().ToString('N'))"
    & "$src/Check/Run.ps1" -Results $results -Compiler $cc -Repeats 2 -Probes -Profile
}
