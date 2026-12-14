param(
    [Parameter(Mandatory)][string]$Legacy,
    [Parameter(Mandatory)][string]$Data,
    [Parameter(Mandatory)][string]$Work,
    [string]$Compiler='clang++.exe',
    [string]$Python='python.exe'
)
$ErrorActionPreference='Stop'
$src="$PSScriptRoot/../../16-EXAMM-13"
$work=(New-Item -ItemType Directory -Force -Path $Work).FullName
$stage=(New-Item -ItemType Directory -Force -Path "$work/EXAMM14").FullName
& $Python -B "$PSScriptRoot/Export.py" --check
if($LASTEXITCODE){throw 'Export mismatch'}
foreach($file in 'Bed.hlsl','Motion.hlsl'){Copy-Item -LiteralPath "$PSScriptRoot/$file" -Destination $stage}
foreach($file in 'motion.json','transport.json'){Copy-Item -LiteralPath "$src/Train/Duration/$file" -Destination $stage}
& $Compiler -std=c++20 -O2 -static -municode "$src/Test/Proposal.cpp" -ld3d11 -ld3dcompiler_47 -o "$work/Proposal.exe"
if($LASTEXITCODE){throw 'Parity build failed'}
& $Python -B "$src/Test/Proposal.py" $Legacy $Data $work $stage --out "$work/Proposal.csv"
if($LASTEXITCODE){throw 'Proposal parity failed'}
