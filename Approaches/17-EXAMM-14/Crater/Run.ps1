param(
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][string]$Work,
    [string]$Compiler='clang++.exe',
    [switch]$BuildOnly
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath $Root).Path
$src="$project/Approaches/16-EXAMM-13/Impact"
$assets="$project/Assets/StreamingAssets/Approaches"
$out=(New-Item -ItemType Directory -Force -Path $Work).FullName
# Reuse the public-ABI test without modifying any player or solver source.
$check=Get-Content -LiteralPath "$src/Check.cpp" -Raw
$check=$check.Replace('int wmain(int argc','int archived_driver(int argc').Replace('(dir/"Impact13.dll")','(dir/(filesystem::exists(dir/"Impact14.dll")?"Impact14.dll":"Impact13.dll"))')
[IO.File]::WriteAllText("$out/CheckLocal.h",$check)
& $Compiler -std=c++20 -O3 -static -municode "-I$out" "-I$src" "$PSScriptRoot/Crater.cpp" -ld3d11 -o "$out/Crater.exe"
if($LASTEXITCODE){throw 'Compilation failed'}
if($BuildOnly){return}
foreach($id in '16-EXAMM-13','17-EXAMM-14'){
    $options=@("$assets/$id")
    if($id -eq '17-EXAMM-14'){$options+='removed'}
    & "$out/Crater.exe" @options | Set-Content -Encoding ascii "$out/$id.txt"
    if($LASTEXITCODE){throw "Test failed for $id"}
    Get-Content "$out/$id.txt" | Select-String 'mode=|t_ms=500'
}
