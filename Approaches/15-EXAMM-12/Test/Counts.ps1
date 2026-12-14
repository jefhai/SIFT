param([Parameter(Mandatory)][string]$Scratch,[string]$Compiler='clang++.exe',[switch]$CompileOnly)
$ErrorActionPreference="Stop"
$dest=(New-Item -ItemType Directory -Force -Path $Scratch).FullName
Push-Location (Split-Path -Parent $PSScriptRoot)
try{
    $hostSource=Get-Content -Raw -LiteralPath 'Bench/Trial.cpp'
    $a=$hostSource.IndexOf('void moveTool(')
    $b=$hostSource.IndexOf('double validateBed(')
    if($a -lt 0 -or $b -lt $a){throw 'Missing shared pose generator'}
    [IO.File]::WriteAllText("$dest/Stroke.h",$hostSource.Substring($a,$b-$a))
    & $Compiler -std=c++17 -O3 -static Test/Counts.cpp "-I$dest" -ld3d11 -ld3dcompiler_47 -o "$dest/Counts.exe"
    if($LASTEXITCODE){throw 'Counters failed to compile'}
    if(!$CompileOnly){
        & "$dest/Counts.exe" '../../Assets/StreamingAssets/Approaches/15-EXAMM-12' 'Results/counts.csv'
        if($LASTEXITCODE){throw 'Instrumented run failed'}
    }
}finally{Pop-Location}
