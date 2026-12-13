# Full-bed DLL comparison

Run [Bench.cpp](Bench.cpp) from a Windows x64 machine with hardware D3D11, LLVM-MinGW and Node 18 or later. Build the scene DLLs and their compute shaders first. This runner calls the same exported entry points as the simulator. Each run opens a new native scene and checks its first zero-step output byte for byte against the first selected arm's `Bed.bin`.

## Reproduce

From this folder in PowerShell, build the benchmark and the independent CPU sphere scanner.

```powershell
$build = Join-Path $env:TEMP 'SiftTraceTools'
New-Item -ItemType Directory -Force -Path $build | Out-Null
$assets = (Resolve-Path '../../../Assets/StreamingAssets/Approaches').Path
$out = Join-Path $build ('results-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
clang++.exe -std=c++17 -O3 -Wall -Wextra -static -municode Bench.cpp -ld3d11 -o "$build/TraceBench.exe"
if ($LASTEXITCODE) { throw 'Benchmark compilation failed' }
clang++.exe -std=c++17 -O3 -Wall -Wextra -static ../../04-EXAMM-2/Dense3D/Geometry.cpp -o "$build/Geometry.exe"
if ($LASTEXITCODE) { throw 'Scanner compilation failed' }
& "$build/TraceBench.exe" $assets $out 1 3 244 all
if ($LASTEXITCODE) { throw 'Benchmark failed' }
$files = @((Get-ChildItem -LiteralPath "$out/captures" -Filter '*.bin' -File).FullName)
if ($files.Count) {
    & "$build/Geometry.exe" @files | Set-Content "$out/geometry.csv" -Encoding ascii
    if ($LASTEXITCODE) { throw 'Geometry scan failed' }
}
node Analyse.cjs $out
if ($LASTEXITCODE) { throw 'Analysis failed' }
node Report.cjs $out
if ($LASTEXITCODE) { throw 'Report failed' }
```

The CLI accepts `TraceBench.exe APPROACHES DEST [REPEATS] [PATH_COUNT] [LAST_FRAME] [ARMS]`. The destination must be fresh or empty. The four optional arguments default to `1 3 244 all`. Repeats range from 1 to 20, path count from 1 to 3 and last frame from 1 to 244. For a short straight dig using just the two single-step implementations, replace the last four arguments with `1 1 74 'trace,examm3'`. Only selected DLLs are required. One full repeat across all three paths and five arms produces 30 captures, about 888 MB.

| Arm | DLL | Substeps |
|---|---|---|
| baseline | 04-EXAMM-2/EXAMM2.dll | Original policy |
| trace | 05-TRACE/TRACE.dll | 0 |
| examm3 | 06-EXAMM-3/EXAMM3.dll | 0 |
| trace-half | 05-TRACE/TRACE.dll | 1 |
| examm3-half | 06-EXAMM-3/EXAMM3.dll | 1 |

The four new arms use the exported `Substeps` setter before posing the tool. Policy 0 selects single steps. Policy 1 requests automatic half steps during buried motion. The DLL chooses when to activate them and reports the cumulative split count through `passes`. In the archived baseline that field instead counts local position corrections. Every arm receives eight nominal 1/480 s steps per 60 Hz frame. The straight, tilt and reverse paths follow [the archived Dense3D input](../../04-EXAMM-2/Dense3D/Bench.cpp) with 12 slats and the same frame indexing. Run order rotates across paths and repeats.

The viewer is intended for the complete five-arm, three-path, single-repeat run above. For shortened pilots or subsets use Analyse.cjs alone.

## Observations

* `plan.csv` records expected arms, paths, repeats, final frames and requested policies. `timings.csv` records one sample per nominal frame. D3D11 timestamps bracket a single eight-step callback including the scene's output copy. The host waits for completion, then queues a zero-step callback to drain the ready controller sample. The drain, staging readback, validation, CSV writes and capture files are outside the interval. These measurements exclude Unity rendering and should not be read as rendered frame rates.
* Every frame, including every intermediate frame of a shortened run, checks all 1,850,398 grain IDs. Centre positions must be finite and inside the diagnostic bounds. Each radius must match the initial radius exactly. Each controller observation must arrive with a valid basket-zone mass and forecast. The benchmark stops on a missing sample, invalid state, disjoint query or device error. It preserves reported allocation overflow for analysis. In TRACE, unsuccessful edge allocations are counted before evaluation. The arms can evaluate different neighbourhoods, so directed evaluation totals are workload measures.
* `frames.csv` reports intervals ending at frames 12, 42, 74, 101, 164, 184, 243, 244 and the requested endpoint, dropping duplicates or unreached frames. GPU time and directed contact counters are interval totals. Passes and waits are cumulative. Height statistics and basket-zone mass are instantaneous. Mass uses a sphere density of 1600 kg/m³. The basket zone includes buried material. Grains above 75 mm at frame 101 measure lift height regardless of whether those grains are inside the scoop.
* `step` displacements compare a snapshot to the preceding snapshot or the initial bed. The final 243-to-244 interval is one nominal frame. `hold` displacements compare to frame 184, yielding one simulated second at frame 244. Earlier rows have zero placeholders. `bed` displacements compare to the initial bed. RMS uses every ID and three-dimensional centre distance. Columns ending in `over_01` count distances greater than 0.1 mm.
* `captures/<arm>-<path>-<repeat>-<frame>.bin` contains the post-solve frame 74 and 244 positions whenever reached. Each file has 1,850,398 consecutive little-endian float32 records of x, y, z and radius in metres, in persistent ID order. The [CPU geometry scanner](../../04-EXAMM-2/Dense3D/Geometry.md) independently measures residual overlap. Use only these captures in `geometry.csv`. The scanner's optional rear-plate mode assumes a straight dig at frame 74.

[Analyse.cjs](Analyse.cjs) checks the planned run count, interval totals, motion and telemetry, independently recomputes position summaries and creates `captures.csv` with SHA-256 hashes. It joins `geometry.csv` when available. `summary.csv` contains one row per run, with absent measurements left empty. `comparison.csv` gives equal-weight means across the same paths and repeats for each arm. Its p95 column averages each run's nearest-rank 95th percentile. Its baseline ratio divides mean total GPU time by the baseline mean on that plan. Use `node Analyse.cjs RESULTS_DIR --csv-only` to recheck compact archives without rereading binary captures or regenerating hashes.

The reference arm provides a software comparison. No physical measurement of real litter is supplied by this test. Identical mass or a successful run can coexist with deep sphere overlap and persistent drift.
