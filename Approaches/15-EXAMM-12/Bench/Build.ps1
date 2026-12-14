param([string]$Compiler='clang++.exe',[string]$Out="$PSScriptRoot/../../../Checks/Examm12/Bench")
$ErrorActionPreference='Stop'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
foreach ($name in 'Trial','Transmission') {
    & $Compiler -std=c++20 -O3 -static -municode '-Wl,--threads=1' "$PSScriptRoot/$name.cpp" -ld3d11 -ld3dcompiler_47 -o "$Out/$name.exe"
    if ($LASTEXITCODE) { throw "Build failed for $name" }
}
