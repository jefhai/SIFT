# Test the compiled runtime shaders using the frozen graph fixture.
param(
    [string]$Compiler='clang++.exe',
    [string]$Build="$PSScriptRoot/../../../Checks/TraceParity",
    [string]$Assets="$PSScriptRoot/../../../Assets/StreamingAssets/Approaches",
    [string]$Cases="$PSScriptRoot/GraphCases.bin",
    [string]$Report,
    [switch]$CpuOnly
)
$ErrorActionPreference='Stop'
$compilerPath=(Get-Command $Compiler -CommandType Application).Source
$exe=Join-Path (New-Item -Path $Build -ItemType Directory -Force).FullName 'GraphParity.exe'
$previousPath=$env:Path
try {
    $env:Path=(Split-Path -Parent $compilerPath)+';'+$previousPath
    & $compilerPath -std=c++17 -O3 -Wall -Wextra -static "$PSScriptRoot/GraphParity.cpp" -ld3d11 -o $exe
    if($LASTEXITCODE){throw 'GraphParity.cpp compilation failed'}
    if($CpuOnly){
        & $exe $Cases --cpu-only
        if($LASTEXITCODE){throw 'Graph fixture verification failed'}
        return
    }
    $hashes=@()
    foreach($path in $Cases,"$PSScriptRoot/../Training/weights.json"){
        $hash=(Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
        $hashes+="$(Split-Path -Leaf $path) sha256=$hash"
    }
    foreach($model in '05-TRACE','06-EXAMM-3'){
        foreach($stage in 'IndexNodes','Encode','Memory','Advance'){
            $name="$model/$stage.cso"
            $hash=(Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $Assets $name)).Hash.ToLowerInvariant()
            $hashes+="$name sha256=$hash"
        }
    }
    $results=& $exe $Cases $Assets
    $status=$LASTEXITCODE
    $results
    if($status){throw 'Compiled graph comparison failed'}
    if($Report){$hashes+@($results) | Set-Content -LiteralPath $Report -Encoding ascii}
} finally {
    $env:Path=$previousPath
}
