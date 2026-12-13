param([string]$Compiler='clang++.exe',[switch]$Check,[switch]$Hardware)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/09-EXAMM-6"
$weights="$src/Evolution/Winners"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/09-EXAMM-6"
$temp="$root/Temp/EXAMM6"
$meta=Get-Content -Raw -LiteralPath "$weights/Aware.json" | ConvertFrom-Json
if($meta.winner.state_words -notin @(1,2)){throw 'Unsupported recurrent state size'}
foreach($item in @(@("$weights/Aware-$($meta.seed)/winner.bin",$meta.sha256),@("$weights/Genome.hlsl",$meta.shader),@("$src/Data/manifest.csv",$meta.data_manifest))){
    if((Get-FileHash -LiteralPath $item[0]).Hash -ne $item[1]){throw "Unexpected model digest for $($item[0])"}
}
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM6.cpp -ld3d11 -o "$temp/EXAMM6.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 6 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 6 HLSL build failed'}
    if($Check){
        & $cc @flags Software.cpp -ld3d11 -o "$temp/Software.exe"
        if($LASTEXITCODE){throw 'CPU smoke build failed'}
        & "$temp/Software.exe" $temp
        if($LASTEXITCODE){throw 'CPU kernel check failed'}
    }
    foreach($f in 'EXAMM6.dll','Predict.cso','LocalPredict.cso','Solve.cso','Observe.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
    Write-Output "Built EXAMM - 6, $($meta.arm) seed $($meta.seed), genome $($meta.winner.id), $($meta.winner.parameters) parameters."
} finally {Pop-Location}
if($Hardware){
    $results="$root/Checks/EXAMM6-$([guid]::NewGuid().ToString('N'))"
    & "$src/Check/Run.ps1" -Results $results -Compiler $cc -Repeats 2 -Probes -Profile
}
