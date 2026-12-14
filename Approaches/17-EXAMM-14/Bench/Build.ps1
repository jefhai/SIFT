param([string]$Compiler='clang++.exe',[Parameter(Mandatory)][string]$Out)
$ErrorActionPreference='Stop'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
foreach ($name in 'Trial','Lift','Equal') {
    & $Compiler -std=c++20 -O3 -static -municode '-Wl,--threads=1' "-I$PSScriptRoot/.." "$PSScriptRoot/$name.cpp" -ld3d11 -ld3dcompiler_47 -o "$Out/$name.exe"
    if ($LASTEXITCODE) { throw "Build failed for $name" }
}
& $Compiler -std=c++20 -O3 -march=native -ffp-contract=off -static "$PSScriptRoot/../../16-EXAMM-13/Reference/Reference.cpp" -o "$Out/Reference.exe"
if ($LASTEXITCODE) { throw 'Build failed for the reference DEM' }
& $Compiler -std=c++20 -O3 -static -shared "$PSScriptRoot/../../16-EXAMM-13/Bench/Contacts.cpp" -o "$Out/Contacts.dll"
if ($LASTEXITCODE) { throw 'Build failed for contact audit' }
foreach ($name in 'Analyze','Detail','Profile') {
    Copy-Item -LiteralPath "$PSScriptRoot/../../16-EXAMM-13/Bench/$name.py" -Destination "$Out/$name.py"
}
