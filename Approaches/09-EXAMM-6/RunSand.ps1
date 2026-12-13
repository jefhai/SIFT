[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Data,
    [Parameter(Mandatory)][string]$Output,
    [string]$Compiler='clang++.exe',
    [string]$Python='python.exe',
    [ValidateRange(1,32)][int]$Workers=1,
    [switch]$GPU,
    [string]$Article
)
$ErrorActionPreference='Stop'
if(Test-Path -LiteralPath $Output){throw 'Choose a new results directory'}
$dataPath=(Resolve-Path -LiteralPath $Data).Path
$paper="$PSScriptRoot/Paper"
$dest=(New-Item -ItemType Directory -Path $Output).FullName
$bin="$dest/bin"
function Invoke-SandPython {
    & $Python -B @args
    if($LASTEXITCODE){throw "Sand experiment failed in $($args[0])"}
}
Invoke-SandPython "$paper/test_paper.py" --data $dataPath
& "$PSScriptRoot/BuildPaper.ps1" -Build $bin -Compiler $Compiler
$names=@('Paper','Control','Continuum','ContinuumControl')
if($GPU){
    & "$PSScriptRoot/BuildSandGPU.ps1" -Build $bin -Compiler $Compiler
    Invoke-SandPython "$paper/neighbours.py"
    $names+='SandGPU'
}
foreach($name in $names){
    $jobs=$Workers
    $runner="$paper/evaluate.py"
    if($name -eq 'SandGPU'){$jobs=1;$runner="$paper/gpu.py"}
    $exe="$bin/$name.exe"
    foreach($tag in '2','2-short','3'){
        $options=@('--data',$dataPath,'--dim',$tag.Substring(0,1),'--exe',$exe,'--workers',$jobs,'--out',"$dest/$name-$tag")
        if($tag -eq '2-short'){$options+='--short'}
        Invoke-SandPython $runner @options
    }
    Invoke-SandPython "$paper/compare.py" "$dest/$name-2" "$dest/$name-2-short" "$dest/$name-3" --out "$dest/$name.json"
}
if($Article){
    Invoke-SandPython "$paper/paired.py" --root $dest --article $Article --out "$dest/paired.json"
}
Invoke-SandPython "$paper/report.py" --root $dest --out "$dest/Report.html"
