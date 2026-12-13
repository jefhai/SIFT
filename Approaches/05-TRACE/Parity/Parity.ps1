param(
    [string]$Compiler='clang++.exe',
    [string]$Build="$PSScriptRoot/../../../Checks/TraceParity",
    [string]$Report,
    [switch]$CompileOnly
)
$ErrorActionPreference='Stop'
$compilerPath=(Get-Command $Compiler -CommandType Application).Source
$training=(Resolve-Path -LiteralPath "$PSScriptRoot/../Training").Path
$exe=Join-Path (New-Item -Path $Build -ItemType Directory -Force).FullName 'TraceParity.exe'
$previousPath=$env:Path
try {
    $env:Path=(Split-Path -Parent $compilerPath)+';'+$previousPath
    & $compilerPath -std=c++17 -O3 -Wall -Wextra -static "$PSScriptRoot/Parity.cpp" -ld3d11 -ld3dcompiler_47 -o $exe
    if($LASTEXITCODE){throw 'Parity.cpp compilation failed'}
    if($CompileOnly){
        & $exe $training --compile-only
        if($LASTEXITCODE){throw 'Probe compilation or input validation failed'}
        return
    }
    $hashes=foreach($name in 'Networks.hlsl','GRU.txt','EXAMM3.txt','weights.json'){
        $hash=(Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $training $name)).Hash.ToLowerInvariant()
        "$name sha256=$hash"
    }
    $results=& $exe $training
    $status=$LASTEXITCODE
    $results
    if($status){throw 'Exported network parity failed'}
    if($Report){
        @($hashes)+@($results) | Set-Content -LiteralPath $Report -Encoding ascii
    }
} finally {
    $env:Path=$previousPath
}
