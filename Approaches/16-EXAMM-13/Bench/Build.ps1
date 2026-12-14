param([string]$Compiler='clang++.exe',[Parameter(Mandatory)][string]$Out)
$ErrorActionPreference='Stop'
New-Item -ItemType Directory -Force -Path $Out | Out-Null
foreach ($name in 'Trial','Transmission','Lift','Check') {
    $dir=if($name -eq 'Check'){"$PSScriptRoot/../Air"}else{$PSScriptRoot}
    & $Compiler -std=c++20 -O3 -static -municode '-Wl,--threads=1' "-I$PSScriptRoot/.." "$dir/$name.cpp" -ld3d11 -ld3dcompiler_47 -o "$Out/$name.exe"
    if ($LASTEXITCODE) { throw "Build failed for $name" }
}
& $Compiler -std=c++20 -O3 -static -shared "$PSScriptRoot/Contacts.cpp" -o "$Out/Contacts.dll"
if ($LASTEXITCODE) { throw 'Build failed for contact audit' }
foreach ($name in 'Analyze','Detail','Profile') {
    Copy-Item -LiteralPath "$PSScriptRoot/$name.py" -Destination "$Out/$name.py"
}
