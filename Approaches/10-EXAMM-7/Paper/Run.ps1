param([string]$Compiler='clang++.exe',[string]$Python='python.exe',[Parameter(Mandatory)][string]$Data,[Parameter(Mandatory)][string]$Output,[ValidateRange(1,24)][int]$Workers=4,[switch]$FittedOnly)
$ErrorActionPreference='Stop'
$harness="$PSScriptRoot/../../09-EXAMM-6/Paper"
$dest=(New-Item -ItemType Directory -Path $Output -Force).FullName
$variants=if($FittedOnly){@('Adapted')}else{@('Graph','Uniform','Adapted')}
foreach($model in $variants){
    $src=if($model -eq 'Adapted'){'Adapted.cpp'}else{'Graph.cpp'}
    if(Test-Path -LiteralPath "$dest/$model-2"){throw 'Use fresh results folders'}
    $flags=@('-std=c++20','-O3','-static','-Wl,--threads=1')
    if($model -eq 'Uniform'){$flags+='-DUNIFORM_MESSAGES'}
    $exe="$dest/$model.exe"
    & $Compiler @flags "$PSScriptRoot/$src" -o $exe
    if($LASTEXITCODE){throw 'Build failed'}
    foreach($tag in '2','2-short','3'){
        $argsList=@('--exe',$exe,'--dim',$tag.Substring(0,1),'--out',"$dest/$model-$tag",'--data',$Data,'--workers',$Workers)
        if($tag -eq '2-short'){$argsList+='--short'}
        & $Python -B "$harness/evaluate.py" @argsList
        if($LASTEXITCODE){throw 'Rollout failed'}
    }
    & $Python -B "$harness/compare.py" "$dest/$model-2" "$dest/$model-2-short" "$dest/$model-3" --out "$dest/$model.json"
    if($LASTEXITCODE){throw 'Score validation failed'}
}
