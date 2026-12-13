param(
    [string]$Compiler='clang++.exe',
    [ValidateRange(1,20)][int]$Repeats=4,
    [ValidateRange(1,3)][int]$Paths=3,
    [string]$Work="$PSScriptRoot\..\..\..\Checks\Dense3D-$(Get-Date -Format 'yyyyMMdd-HHmmss')",
    [switch]$BuildOnly
)
$ErrorActionPreference='Stop'
function Assert-LastExit([string]$Task) {
    if ($LASTEXITCODE -ne 0) { throw "$Task failed with status $LASTEXITCODE" }
}

if (Test-Path -LiteralPath $Work) { throw 'Choose a fresh work directory' }
$Work=(New-Item -ItemType Directory -Path $Work -Force).FullName
$out=Join-Path $Work 'results'
$snap=Join-Path $Work 'snapshots'
$Compiler=(Get-Command $Compiler -CommandType Application).Source
Push-Location -LiteralPath $PSScriptRoot
try {
    $assets=(Resolve-Path '../../../Assets/StreamingAssets/Approaches').Path
    $bed=Join-Path $assets '04-EXAMM-2\Bed.bin'
    foreach ($name in 'Bench','RotationTest','Reference','Geometry') {
        $libs=@()
        if ($name -in 'Bench','RotationTest') { $libs=@('-ld3d11','-ld3dcompiler_47') }
        & $Compiler -std=c++17 -O3 -Wall -Wextra -static "$name.cpp" -o "$Work\$name.exe" @libs
        Assert-LastExit "Compile $name"
    }
    Write-Output "Test binaries in $Work"
    if ($BuildOnly) { return }
    & "$Work\Bench.exe" $assets $out $Repeats $Paths $snap
    Assert-LastExit 'D3D11 benchmark'
    & node Check.cjs $out
    Assert-LastExit 'Benchmark checks'
    & "$Work\Bench.exe" $assets $out 0 $Paths
    Assert-LastExit 'Contact continuity'
    & "$Work\RotationTest.exe" | Set-Content "$out\rotation.txt" -Encoding ascii
    Assert-LastExit 'Rotation checks'
    & "$Work\Reference.exe" "$out\ref100"
    Assert-LastExit 'Short CPU reference'
    & "$Work\Reference.exe" "$out\ref300" 300
    Assert-LastExit 'Extended CPU reference'
    $files=@((Get-ChildItem -LiteralPath $snap -Filter '*.bin' -File).FullName)
    if ($files.Count -ne 16) { throw 'Incomplete snapshot set' }
    & "$Work\Geometry.exe" $bed @files | Set-Content "$out\geometry.csv" -Encoding ascii
    Assert-LastExit 'Sphere geometry'
    $digs=@((Get-ChildItem -LiteralPath $snap -Filter '*-74.bin' -File).FullName)
    & "$Work\Geometry.exe" --dig @digs | Set-Content "$out\dig.csv" -Encoding ascii
    Assert-LastExit 'Location of severe compression'
    & node Slices.cjs $snap $bed $out
    Assert-LastExit 'Cross-sections'
    & node Report.cjs $out
    Assert-LastExit 'Comparison report'
    Write-Output "Open $out\Comparison.html"
} finally {
    Pop-Location
}
