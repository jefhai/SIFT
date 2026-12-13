# Lateral shaking with an equal starting load

The [dig-and-lift test](Review.cpp) lets each solver collect its own load.
That measures the complete sequence but can obscure differences in
drainage. [Equal.cpp](Equal.cpp) starts each solver from the same raised
load and follows the same particle IDs through the hold and shake branches.

## Initial state

From the initial bed, select grains with centre coordinates within ±50 mm
on both horizontal axes and bottom surface at least 45 mm above the tray
floor. Rigidly transfer that upper section to the scoop's local coordinates,
subtracting 45 mm from local height. The scoop starts 2.5 mm below the
usual raised pose at pitch −0.09 and yaw −0.15 radians. The 12- and 21-slat
variants share the same pose. The 10,316 moved IDs weigh 44.969495 g.
All other IDs remain in the original bed. Total mass remains 8.357807 kg.

Isolated output directories contain copies of the DLL, shader files and
replacement seed. The application assets remain untouched. The common
prepared bed has SHA-256
`5c25da3d58bf314bf8d74755e17fe94b0f8089d4e4c7dd8f8dc9524e161567d6`.
Every scene checks its actual starting positions and radii against the
prepared array and verifies the initial load. The original scene's
initialization sets zero translational motion. Sleep flags and internal
representation differ across solvers.

## Schedule and probes

Frame −1 records the identical rest state. Frame 0 records a shared 2.5 mm
upward wake over 1/60 s. This lets stationary-grain solvers respond to the
moving surface. It also initiates drainage. Loads can already differ by
frame 0. Frames 1–120 hold the raised pose or follow the same world-axis
targets as the player, with x offset 9 sin(33t) mm and z offset 4 sin(24t)
mm, t in seconds. Combined horizontal speed is limited to 0.29 m/s.
Frames 121–150 recenter and settle. The test reads all positions once per
1/60 s frame. It does not measure throughput.

- `mass_g` sums the original cohort inside the scoop's local measurement
  prism, ±53 mm across, ±64 mm along and 0–50 mm above the slat plane.
  `held_fraction` divides by the identical starting mass. `elevated_g`
  includes all cohort members above world height 75 mm, including those
  in flight.
- `slat_centres` counts cohort centres inside a bar between the brace
  and end ribs. `crossings` flags a complete downward traversal of the
  3 mm thickness in one observed interval when the straight segment
  passes through bar material at the midplane. Curved paths or a
  traversal over several frames can evade this proxy. A counted segment
  also cannot prove the true subframe path.
- `isolated` requires a cohort centre above 75 mm and inside the central
  ±50 by ±49 mm region. Within this region the nearest slat and centre
  brace and all other grains must each have a surface gap over 0.20 mm.
  `isolated_still` requires less than 1 µm of centre motion since the
  previous observation. The fraction uses isolated IDs as its denominator
  and stays blank without one or at initialization. `isolated_still_5`
  counts IDs meeting both criteria for at least five consecutive frames.
  This conservative subset does not detect mutual support by floating
  clusters or diagnose a solver's internal sleep state.
- `tray_leaks` counts all bed IDs penetrating the floor or rounded
  side by more than 1 µm. Every radius must remain unchanged.

In the two baseline runs the 12-slat stationary and shaken loads at
frame 150 were 7.432 g and 0.188 g for Grain, 3.749 g and 0.733 g for
compact TRACE. With 21 slats the corresponding pairs were 24.585 g and
13.470 g, then 23.387 g and 14.557 g. None of the eight baseline arms
showed a sampled slat centre intrusion, complete crossing, tray violation
or five-frame isolated stall. These single strokes give no estimate of
repeat variability or physical drainage accuracy.

## Reproduce

Build the scene DLLs first. Run from the project root using LLVM-MinGW,
Windows and a D3D11 adapter. Use new output directories. Mode
`prepare` writes the baseline inputs without opening a graphics device.

```powershell
$src = 'Approaches/12-EXAMM-9/Shake'
$assets = 'Assets/StreamingAssets/Approaches'
$work = 'Checks/Examm9/Equal'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -static -municode '-Wl,--threads=1' "$src/Equal.cpp" -ld3d11 -o "$work/Equal.exe"
if ($LASTEXITCODE) { throw 'Equal-load build failed' }
& "$work/Equal.exe" $assets "$work/Prior" prior
if ($LASTEXITCODE) { throw 'Baseline comparison failed' }
& "$work/Equal.exe" $assets "$work/New" new
if ($LASTEXITCODE) { throw 'EXAMM - 9 comparison failed' }
Get-FileHash "$work/Prior/*/Bed.bin", "$work/New/*/Bed.bin"
```

Each output contains `ids.csv` and the position inputs. The two
simulation modes also produce `equal.csv`. The expected row counts
are 1,216 and 608 respectively. Each solver uses four independent
arms of 152 observations.
