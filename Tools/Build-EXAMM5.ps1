param([string]$Compiler='clang++.exe',[switch]$Check,[switch]$Hardware)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/08-EXAMM-5"
$weights="$src/Evolution/Winners/Small"
$payload="$root/Assets/StreamingAssets/Approaches"
$out="$payload/08-EXAMM-5"
$temp="$root/Temp/EXAMM5"
$meta=Get-Content -Raw -LiteralPath "$weights/winner.json" | ConvertFrom-Json
if($meta.winner.state_words -notin @(1,2)){throw 'Unsupported recurrent state size'}
foreach($item in @(@("$weights/winner.bin",$meta.sha256),@("$weights/Genome.hlsl",$meta.shader),@("$src/Data/manifest.csv",$meta.data_manifest))){
    if((Get-FileHash -LiteralPath $item[0]).Hash -ne $item[1]){throw "Unexpected model digest for $($item[0])"}
}
$cc=(Get-Command -CommandType Application $Compiler).Source
New-Item -ItemType Directory -Path $out,$temp -Force|Out-Null
Push-Location $src
try {
    $flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
    & $cc @flags -shared EXAMM5.cpp -ld3d11 -o "$temp/EXAMM5.dll"
    if($LASTEXITCODE){throw 'Native EXAMM - 5 build failed'}
    & $cc @flags Compile.cpp -ld3dcompiler_47 -o "$temp/Compile.exe"
    if($LASTEXITCODE){throw 'Kernel compiler build failed'}
    & "$temp/Compile.exe" $temp
    if($LASTEXITCODE){throw 'EXAMM - 5 HLSL build failed'}
    if($Check){
        & $cc @flags Software.cpp -ld3d11 -o "$temp/Software.exe"
        if($LASTEXITCODE){throw 'CPU smoke build failed'}
        & "$temp/Software.exe" $temp
        if($LASTEXITCODE){throw 'CPU kernel check failed'}
    }
    foreach($f in 'EXAMM5.dll','Predict.cso','LocalPredict.cso','Solve.cso','Observe.cso'){
        Copy-Item -LiteralPath "$temp/$f" -Destination "$out/$f" -Force
    }
    Copy-Item -LiteralPath "$payload/02-Grain/Bed.bin" -Destination "$out/Bed.bin" -Force
    Write-Output "Built EXAMM - 5, $($meta.arm) seed $($meta.seed), genome $($meta.winner.id), $($meta.winner.parameters) parameters."
} finally {Pop-Location}
if($Hardware){
    $results="$root/Checks/EXAMM5-$([guid]::NewGuid().ToString('N'))"
    & "$src/Check/Run.ps1" -Results $results -Compiler $cc -Repeats 2 -Probes -Profile
}
