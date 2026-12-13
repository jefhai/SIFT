param(
    [Parameter(Mandatory)][string]$Build,
    [string]$Compiler='clang++.exe',
    [string]$Results,
    [switch]$Hardware,
    [switch]$Reuse
)
$ErrorActionPreference='Stop'
$evolution=(Resolve-Path "$PSScriptRoot/..").Path
$work=(New-Item -ItemType Directory -Force -Path $Build).FullName
$exe="$work/ContactAudit5.exe"
$source=''
foreach($name in 'DEM-5021','DEM-6451','DEM-8933','Blend-5021','Blend-6451','Blend-8933'){
    $dir="$evolution/Winners/$name"
    $meta=Get-Content "$dir/winner.json" -Raw|ConvertFrom-Json
    if($meta.sha256 -ne (Get-FileHash "$dir/winner.bin").Hash -or $meta.shader -ne (Get-FileHash "$dir/Genome.hlsl").Hash){throw "Stale checkpoint $name"}
    $code=(Get-Content "$dir/Genome.hlsl" -Raw).Replace('inout float2 hidden','float2& hidden')
    $code=[regex]::Replace($code,'(?<![\w.])(\d+\.\d*|\.\d+)([eE][-+]?\d+)?(?![\w.])',{'{0}f' -f $args[0].Value})
    $source+='namespace '+$name.Replace('-','')+" {"+[Environment]::NewLine+$code+[Environment]::NewLine+"}"+[Environment]::NewLine
}
if(!$Reuse){
    [IO.File]::WriteAllText("$work/Models.inc",$source)
    & $Compiler "-I$work" -std=c++20 -O2 -static "$PSScriptRoot/Hardware.cpp" -ld3d11 -ld3dcompiler_47 -o $exe
    if($LASTEXITCODE){throw 'Hardware audit compilation failed'}
} elseif($source -cne [IO.File]::ReadAllText("$work/Models.inc")){throw 'Model changed. Rebuild without -Reuse.'}
if($Hardware){
    if(!$Results){throw 'Pass a fresh -Results directory with -Hardware'}
    & $exe $evolution --hardware $Results
} else {
    & $exe $evolution --cpu
}
if($LASTEXITCODE){throw 'Contact audit failed'}
