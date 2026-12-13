# Independent bed geometry check

[Geometry.cpp](Geometry.cpp) measures residual interpenetration in saved centre and radius arrays after the GPU has finished projecting positions. It rebuilds the neighbor search on the CPU and includes every grain, even those marked asleep in the simulation. No shader state, contact history, velocity, active-set filter or scoop pose is needed.

## Run

From the Sift project root in PowerShell, compile the standalone C++17 tool and check the initial scene bed.

```powershell
New-Item -ItemType Directory -Path Checks -Force | Out-Null
clang++.exe -std=c++17 -O3 -Wall -Wextra -static Approaches/04-EXAMM-2/Dense3D/Geometry.cpp -o Checks/Geometry.exe
if ($LASTEXITCODE) { throw 'Geometry compilation failed' }
& ./Checks/Geometry.exe ./Assets/StreamingAssets/Approaches/04-EXAMM-2/Bed.bin
```

For several snapshots, pass their paths in the desired order. The program prints one header and one CSV row per file. Each row uses the filename without its directory or last extension, so use unique stems. For example, with full-bed captures in a subdirectory of Checks, run

```powershell
$files = Get-ChildItem -LiteralPath ./Checks/dense-full-snapshots -File -Filter '*.bin' |
    Sort-Object Name | Select-Object -ExpandProperty FullName
& ./Checks/Geometry.exe @files | Set-Content -Encoding ascii ./Checks/geometry.csv
if ($LASTEXITCODE) { throw 'Geometry check failed. Discard partial output.' }
```

Inputs contain consecutive little-endian IEEE 754 single-precision values `x, y, z, radius` in metres, 16 bytes per grain without a header. Run on a little-endian host. The tool rejects empty, truncated-record, nonfinite and nonpositive-radius inputs. It accepts smaller fixtures, so verify `grains` is **1,850,398** on every full-bed row. A file truncated by a whole number of records can otherwise look valid.

## Measurement

An additional command, `Geometry.exe --dig ...`, takes only straight-path frame 74 captures with names ending in `-74.bin`. The pose is fixed to the end of the sweep in [Bench.cpp](Bench.cpp), centred at (66, 18, 50) mm with pitch 0.10 and yaw −0.15 radians. For each overlapping pair it transforms the midpoint between the two centres into scoop coordinates and measures Euclidean distance to the solid rear plate. The plate is centred at (0, 19.5, −65.5) mm with half-extents (56, 22.5, 1.5) mm, matching [the tool shader](../../03-EXAMM/Contacts.hlsl). In [dig.csv](results/dig.csv) the first distance band includes 3 mm, and the next runs from above 3 through 10 mm. Severe pairs exceed 50% of summed radii. Each participating grain contributes once to `severe_grains` regardless of its number of neighbours. The position measure tests proximity only. It does not attribute a force to the tool or distinguish the two sides of the plate.

For each unordered pair, compute the centre distance in double precision. A pair counts only if the distance is strictly smaller than the sum of its radii. An exactly tangent pair contributes zero contacts. Coincident centres give an overlap equal to the entire sum of the radii.

```text
span = radius A + radius B
overlap = span − distance
fraction = overlap / span
```

The grid cell width is at least twice the largest observed radius. Every overlapping pair therefore lies in one cell or two adjacent cells. A counting sort groups particles by cell. Each particle checks later members of its own cell and the 13 forward neighbors, visited in five contiguous spans. These are the positive x neighbor, the three cells in the next y row and the nine cells on the next z plane. A one-cell halo avoids wraparound. Widening the cells for sparse inputs bounds the grid allocation without removing eligible pairs.

Before any user files are processed, the program compares the exact set of grain-index pairs against a brute-force distance calculation. It checks a deterministic 521-grain 3D fixture, a planar variant and a singleton. The fixtures include negative coordinates, unequal radii, exact tangency, near tangency and coincident centres. Each grid pair must erase exactly one expected pair, with none left over. Every full snapshot also checks that the degree sum equals twice the pair count.

| CSV fields | Definition |
|---|---|
| `overlapping_pairs` | Strictly overlapping, unique grain pairs at the snapshot instant |
| `mean_overlap_um`, `p50_overlap_um`, `p95_overlap_um`, `p99_overlap_um`, `max_overlap_um` | Depths in micrometres among overlapping pairs. Percentiles use nearest rank. All depth and fraction summaries are zero when there are no overlaps. |
| `max_overlap_fraction` | Largest overlap divided by the corresponding sum of radii, on a scale from 0 to 1. The deepest absolute overlap can occur in a different pair. |
| `over_44um`, `over_9pct`, `over_50pct` | Counts strictly above 44 µm, 9% of the pair span and 50% of the pair span, respectively |
| `mean_degree`, `max_degree`, `grains_with_overlap` | Mean and maximum simultaneous overlapping neighbors per grain, and number of grains with a positive degree. The mean includes isolated grains. |

The 44 µm threshold corresponds to the [contact shader's](../Contacts.hlsl) compression input limit. The 9% threshold corresponds to its additional deep-overlap correction. The 50% count highlights extreme geometric interpenetration. These are diagnostics on saved positions. The shader evaluates free predicted positions earlier in the step, so these counts cannot establish how often a limiter activated. Directional evaluations accumulated over multiple updates are also distinct from this instantaneous unordered count.

## Initial bed reference

The unchanged initial 04 scene file yielded the following CPU measurements before scoop motion.

| Quantity | Result |
|---|---:|
| Grains | 1,850,398 |
| Overlapping pairs | 3,883,990 |
| Mean / median overlap | 4.867 / 2.300 µm |
| 95th / 99th percentile | 18.223 / 34.684 µm |
| Largest absolute overlap | 181.404 µm |
| Largest relative overlap | 13.7116% |
| Pairs above 44 µm | 17,754 (0.4571%) |
| Pairs above 9% / 50% of span | 54 / 0 |
| Mean / maximum degree | 4.198 / 18 |
| Grains with any overlap | 1,762,934 (95.27%) |

A single Windows x64 run took approximately 0.35 seconds including process startup, file loading and the small brute-force tests. This is offline analysis time. It does not enter GPU frame timing.

The initial packing already contains overlaps. Compare a trajectory with that reference and with a matched snapshot of another method at the same frame. A change in the mean alone can reflect a different set of touching grains. Check the count, tail depths and relative extremes together. Geometry alone cannot establish force error, spin, energy conservation, support against gravity, correct memory reuse or accuracy for real bentonite. This check excludes contacts with the tray and scoop.
