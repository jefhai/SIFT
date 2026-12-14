param(
    [Parameter(Mandatory)][string]$Work,
    [string]$Data,
    [string]$Test,
    [string]$Python='python.exe',
    [string]$Compiler='clang++.exe',
    [switch]$Resume
)
$ErrorActionPreference='Stop'
if(!$Resume){
    if(Test-Path -LiteralPath $Work){throw 'Choose an unused output path, or resume an existing study.'}
    if(!$Data -or !$Test){throw 'Supply the Sand prefix and test directories.'}
    $Data=(Resolve-Path -LiteralPath $Data).Path
    $Test=(Resolve-Path -LiteralPath $Test).Path
    $Python=(Get-Command -CommandType Application $Python).Source
    $source=(Resolve-Path "$PSScriptRoot/../../..").Path
    $project='17-EXAMM-14/Sand'
    & $Python -B "$source/17-EXAMM-14/Data/Prepare.py" $Data --verify
    if($LASTEXITCODE){throw 'Prefix verification failed'}
    foreach($row in Import-Csv "$source/16-EXAMM-13/Table5/inputs.csv"){
        if((Get-FileHash -LiteralPath (Join-Path $Test $row.file)).Hash -ne $row.sha256){throw "Test data mismatch $($row.file)"}
    }
    $Work=(New-Item -ItemType Directory -Path $Work).FullName
    foreach($name in 'Bin','Dashboard','Cache','Run','Logs','Code'){New-Item -ItemType Directory -Path "$Work/$name"|Out-Null}
    $code="$Work/Code"
    & "$PSScriptRoot/Build.ps1" -Out "$Work/Bin" -Compiler $Compiler -Python $Python
    if($LASTEXITCODE){throw 'Long-run shader build failed'}
    foreach($name in '09-EXAMM-6/Paper/records.py','16-EXAMM-13/Table5/Inputs.py','17-EXAMM-14/Data/manifest.csv',
        "$project/Fit.py","$project/Preview.py","$project/Results/Refine/D2/Selected.json","$project/Results/Refine/D3/Selected.json"){
        New-Item -ItemType Directory -Force (Split-Path -Parent "$code/$name")|Out-Null
        Copy-Item -LiteralPath "$source/$name" -Destination "$code/$name"
    }
    Copy-Item -LiteralPath $PSScriptRoot -Recurse -Destination "$code/$project/Long"
    foreach($name in 'Training.html','Viewer.js'){Copy-Item -LiteralPath "$PSScriptRoot/$name" -Destination "$Work/Dashboard"}
    [IO.File]::WriteAllText("$Work/Local.json",(@{data=$Data;test=$Test;python=$Python}|ConvertTo-Json))
    Copy-Item -LiteralPath "$PSScriptRoot/Start.ps1" -Destination "$Work/Start.ps1"
}
$Work=(Resolve-Path -LiteralPath $Work).Path
$localRun=Get-Content -Raw -LiteralPath "$Work/Local.json"|ConvertFrom-Json
$long="$Work/Code/17-EXAMM-14/Sand/Long"
function Test-StudyProcess([string]$Name){
    $record="$Work/Logs/$Name.pid"
    if(!(Test-Path -LiteralPath $record)){return $false}
    $process=Get-Process -Id ([int](Get-Content -Raw -LiteralPath $record)) -ErrorAction SilentlyContinue
    return ($null -ne $process -and $process.ProcessName -like 'python*')
}
function Start-StudyProcess([string]$Name,[string[]]$Options){
    $stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
    foreach($ext in 'log','err'){
        $file="$Work/Logs/$Name.$ext"
        if(Test-Path -LiteralPath $file){Move-Item -LiteralPath $file -Destination "$Work/Logs/$Name.$stamp.$ext"}
    }
    $quoted=@($Options|ForEach-Object {'"'+$_+'"'})
    $proc=Start-Process -FilePath $localRun.python -WorkingDirectory $Work -ArgumentList $quoted -WindowStyle Hidden -PassThru -RedirectStandardOutput "$Work/Logs/$Name.log" -RedirectStandardError "$Work/Logs/$Name.err"
    $proc.Id|Set-Content -LiteralPath "$Work/Logs/$Name.pid"
    Write-Output "$Name PID $($proc.Id)"
}
function Get-StudyCount([int]$Dim){
    $path="$Work/Cache/D$Dim.count"
    if(!(Test-Path -LiteralPath $path)){return 0}
    return [int](Get-Content -Raw -LiteralPath $path)
}
if((Test-Path -LiteralPath "$Work/Run/Latest.json") -and (Get-Content -Raw -LiteralPath "$Work/Run/Latest.json"|ConvertFrom-Json).finished){throw 'This experiment has completed.'}
if(!(Test-StudyProcess 'cache') -and ((Get-StudyCount 2) -lt 1000 -or (Get-StudyCount 3) -lt 1000)){
    Start-StudyProcess 'cache' @('-B','-u',"$long/Data.py","$Work/Cache",$localRun.data)
}
if(Test-StudyProcess 'train'){Write-Output 'Training is already running.';return}
while((Get-StudyCount 2) -lt 48 -or (Get-StudyCount 3) -lt 20){
    if(!(Test-StudyProcess 'cache')){throw 'Check Logs/cache.err'}
    Start-Sleep -Seconds 3
}
if(Test-Path -LiteralPath "$Work/PAUSE"){Move-Item -LiteralPath "$Work/PAUSE" -Destination "$Work/Logs/resumed-$(Get-Date -Format yyyyMMdd-HHmmss)"}
Start-StudyProcess 'train' @('-B','-u',"$long/Train.py",$Work,$localRun.data,$localRun.test,'--hours','96')
Write-Output "$Work/Dashboard/Training.html"
