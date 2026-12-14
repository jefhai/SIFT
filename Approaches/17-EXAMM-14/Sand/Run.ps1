param(
  [Parameter(Mandatory)][string]$Data,
  [Parameter(Mandatory)][string]$Test,
  [Parameter(Mandatory)][string]$Work,
  [string]$Compiler='clang++.exe',[string]$Python='python.exe',[switch]$NoPreviews
)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $Work){throw 'Choose a fresh experiment directory.'}
$dir=(New-Item -ItemType Directory -Path $Work).FullName
$dash=(New-Item -ItemType Directory -Path "$dir/Dashboard").FullName
foreach($item in 'Viewer.js','Training.html'){Copy-Item -LiteralPath "$PSScriptRoot/$item" -Destination $dash}
& $Python -B "$PSScriptRoot/../Data/Prepare.py" $Data --verify
if($LASTEXITCODE){throw 'Training data verification failed'}
foreach($row in Import-Csv "$PSScriptRoot/../../16-EXAMM-13/Table5/inputs.csv"){
    if((Get-FileHash -LiteralPath (Join-Path $Test $row.file)).Hash -ne $row.sha256){throw "Test file mismatch $($row.file)"}
}
& "$PSScriptRoot/Build.ps1" -Out "$dir/Bin" -Compiler $Compiler -Python $Python
& $Python -B "$PSScriptRoot/Fit.py" "$dir/Bin" $Data "$dir/Initial"
if($LASTEXITCODE){throw 'Initial training failed'}
Write-Output "Watch refinement at $dash/Training.html"
$options=@()
if($NoPreviews){$options+='--no-previews'}
& $Python -B "$PSScriptRoot/Refine.py" "$dir/Bin" $Data $Test "$dir/Initial" "$dir/Refine" $dash @options
if($LASTEXITCODE){throw 'Refinement or preview export failed'}
& $Python -B "$PSScriptRoot/Evaluate.py" $dir
if($LASTEXITCODE){throw 'Verification failed'}
