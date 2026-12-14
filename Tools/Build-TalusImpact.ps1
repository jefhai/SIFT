param([string]$Compiler='clang++.exe',[switch]$Check)
$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$src="$root/Approaches/01-Talus"
$output="$root/Assets/StreamingAssets/Approaches/01-Talus"
$temp="$root/Temp/TalusImpact"
New-Item -ItemType Directory -Force -Path $temp,$output | Out-Null
$flags=@('-std=c++17','-O3','-Wall','-Wextra','-static','-Wl,--threads=1')
& $Compiler @flags -shared "$src/Impact.cpp" -o "$temp/TalusImpact.dll"
if($LASTEXITCODE){throw 'Talus impact build failed'}
if($Check) {
    & $Compiler @flags "$src/Impact/Check.cpp" -o "$temp/Verify.exe"
    if($LASTEXITCODE){throw 'Talus impact test compilation failed'}
    & "$temp/Verify.exe"
    if($LASTEXITCODE){throw 'Talus impact test failed'}
}
Copy-Item -LiteralPath "$temp/TalusImpact.dll" -Destination "$output/TalusImpact.dll" -Force
