param(
    [string]$Compiler="clang++.exe",
    [string]$CMake="cmake.exe",
    [string]$Exact="$PSScriptRoot/../../../../Research/exact",
    [string]$Build="$PSScriptRoot/../../../../Checks/FitnessBuild",
    [switch]$LibrariesOnly,
    [switch]$AuditOnly,
    [switch]$Reuse
)
$ErrorActionPreference='Stop'
$pilot=(Resolve-Path "$PSScriptRoot/../../../../Research/EXAMM-pilot").Path
$Exact=(Resolve-Path -LiteralPath $Exact).Path
$Compiler=(Get-Command $Compiler).Source
$env:Path=(Split-Path $Compiler -Parent)+';'+$env:Path
New-Item -ItemType Directory -Force -Path $Build | Out-Null
$Build=(Resolve-Path -LiteralPath $Build).Path
$src=Join-Path $Build "derived"
if($src.StartsWith($Exact,[StringComparison]::OrdinalIgnoreCase) -or $Exact.StartsWith($src,[StringComparison]::OrdinalIgnoreCase)){throw 'Use a separate build directory.'}
function Edit-FitnessSource([string]$path,[string]$from,[string]$to){
    $file=Join-Path $src $path
    $s=[IO.File]::ReadAllText($file)
    if($s.IndexOf($from) -lt 0 -or $s.IndexOf($from) -ne $s.LastIndexOf($from)){throw "Unexpected upstream revision in $file. Expected unique marker $from"}
    [IO.File]::WriteAllText($file,$s.Replace($from,$to))
}
if(!$Reuse){
    # Build a disposable copy with a separate population objective. Preserve the
    # actual fit error in the genome's original validation and binary fields.
    New-Item -ItemType Directory -Path $src -Force | Out-Null
    foreach($part in 'common','weights','rnn','examm','time_series','multithreaded'){
        Copy-Item -LiteralPath "$Exact/$part" -Destination $src -Recurse -Force
    }
    Edit-FitnessSource 'rnn/rnn_genome.hxx' 'double get_fitness() const;' 'double selection_score = -1.0; double get_fitness() const;'
    Edit-FitnessSource 'rnn/rnn_genome.cxx' 'other->best_validation_mse = best_validation_mse;' 'other->best_validation_mse = best_validation_mse; other->selection_score = selection_score;'
    Edit-FitnessSource 'rnn/rnn_genome.cxx' 'double RNN_Genome::get_fitness() const {' 'double RNN_Genome::get_fitness() const { if (selection_score >= 0 && best_validation_mse != EXAMM_MAX_DOUBLE) return selection_score;'
    foreach($part in 'rnn/rnn_genome.cxx','rnn/rnn.cxx','examm/examm.cxx'){
        Edit-FitnessSource $part 'std::chrono::system_clock::now().time_since_epoch().count()' '[](){static thread_local unsigned long seed=std::strtoul(std::getenv("SIFT_SEARCH_SEED") ? std::getenv("SIFT_SEARCH_SEED") : "1",nullptr,10); seed=seed*1664525UL+1013904223UL;return seed >> 1;}()'
    }
    & $CMake -S $pilot -B "$Build/libs" -G 'MinGW Makefiles' "-DEXACT_ROOT=$src" -DCMAKE_BUILD_TYPE=Release "-DCMAKE_CXX_COMPILER=$Compiler"
    if($LASTEXITCODE){throw 'CMake configuration failed'}
    & $CMake --build "$Build/libs" --target examm_strategy examm_nn --parallel 8
    if($LASTEXITCODE){throw 'Library compilation failed'}
}
if($LibrariesOnly){return}
$lib=Join-Path $Build 'libs'
$apps=if($AuditOnly){'Audit','NetworkTest','Sustained'}else{'Audit','NetworkTest','Sustained','Search'}
foreach($app in $apps){
    $name=if($app -eq 'Search'){'Fitness'}else{$app}
    & $Compiler -std=gnu++20 -O3 -DNDEBUG -static -include "$pilot/WindowsCompat.h" "-I$src" "$PSScriptRoot/$app.cpp" '-Wl,--start-group' "$lib/examm/libexamm_strategy.a" "$lib/time_series/libexact_time_series.a" "$lib/common/libexact_common.a" "$lib/weights/libexact_weights.a" "$lib/rnn/libexamm_nn.a" '-Wl,--end-group' -lpthread -ld3d11 -ld3dcompiler_47 -o "$Build/$name.exe"
    if($LASTEXITCODE){throw "$name compilation failed"}
}
& $Compiler -std=c++17 -O3 -static "$PSScriptRoot/TestPhysics.cpp" -o "$Build/TestPhysics.exe"
if($LASTEXITCODE){throw 'Physics regression compilation failed'}
