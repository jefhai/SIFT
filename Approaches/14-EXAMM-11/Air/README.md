# Can an unsupported grain remain frozen?

[Measurements by solver](Results/Comparison.md) · [Release heights](Results/heights.csv) · [Per-ID records](Results/drops.csv) · [Initial state and shader hashes](Results/manifest.csv)

![How many grains remain suspended after release and how far they move before impact](Results/Suspension.svg)

**EXAMM - 11 started all 352 unsupported grains falling within 50 ms.**
EXAMM - 9 and the DEM variant of EXAMM - 10 left every one at its
starting coordinates for a full second. No EXAMM - 11 grain remained
stationary in midair during the last 100 ms either. The standard scoop
stroke alone would have missed this difference. All three eventually
cleared the region above 75 mm after the scoop withdrew.

## What still needs work

At 100 ms a freely falling body should have travelled 49.03 mm. The
EXAMM - 11 isolated grains and horizontal raft members fell 49.05 mm
on average. The **tops of the vertical stacks fell only 39.73 mm**.
Those 24 grains account for 99.19% of the squared vertical error over
all 264 eligible IDs. The table below uses the pre-impact subset at
each checkpoint.

| EXAMM - 11 measurement | 50 ms | 100 ms |
| --- | ---: | ---: |
| Compared grains | 352 | 264 |
| Reference drop | 12.26 mm | 49.03 mm |
| Mean observed drop | 11.78 mm | 48.07 mm |
| Vertical RMSE | 1.34 mm | 2.82 mm |
| Largest lateral shift in a raft | 0.21 mm | 0.42 mm |

The [shape measurements](Results/flight.csv) show no measurable
lateral displacement for isolated grains or stacks. The horizontal
rafts spread even though the fixture supplied no horizontal motion.
The `stack_top` rows are a subset of `stack` and should not be added
to the other rows. These release tests informed model development.
An independent drop experiment is needed to establish generalization.

## Release from rest

[Cold.cpp](Cold.cpp) copies the original DLLs and shaders into a new
scratch directory. It changes only the copied bed. The host lifts 352
existing IDs from a top layer at x > 205 mm, outside the drop region,
keeping the rest of the 1,850,398-grain bed in place. Each grain retains
its original radius and mass. The untouched portion directly below the
test groups is identical between runs. The scoop stays parked at
(450, 400, 400) mm for the entire test.

There are eight replicas of each shape at each of four release heights.
The first centre of each group starts at 80, 120, 210 or 380 mm above
the tray floor. Horizontal spacing is 31 mm across columns and 29 mm
across rows. A single grain has no neighbours. A five-grain horizontal
raft has a centre grain and four neighbours touching it along the x
and z axes. Five grains touch vertically in a stack. The harness checks
256 touching pairs within 0.1 µm and rejects deeper initial overlap.
Each group's lowest surface starts at least 20 mm above the original
bed. All new worlds begin with zero velocity and fresh memory.

The harness reads the output after each of 60 frames, each requesting
eight nominal ticks. An ID counts as suspended at a checkpoint only
when every sampled position has remained within 50 µm of release and
the grain's lowest surface has remained more than 5 mm above the
initial bed's highest surface, 53.913 mm. The exact count also requires
zero measured displacement. This definition uses a fixed reference
height. The test does not measure forces or inspect hidden substeps.
The separate [final 100 ms check](Results/tail.csv) resets that
measurement at 900 ms. This catches grains which move initially but
then stall above the bed. A grain that remains airborne while moving
slowly can fail the ballistic test without registering as stationary.

For a drag-free body released from rest the reference drop is
`½ × 9.80665 × t²` metres. At 50 ms all 352 grains can fall the
reference 12.26 mm before touching the original bed. At 100 ms only
the 264 grains at the upper three release heights are compared with
49.03 mm. By 300 ms all groups could have hit the bed. The
[raw traces](Results/drops.csv) retain the extrapolated free-space
distance at every checkpoint and flag the valid pre-impact subset.
The comparison never scores a ballistic error beyond that subset.

A reduction in frozen grains alone does not establish ballistic accuracy.
Use the pre-impact errors and inspect individual drops, particularly
when the model causes initially resting bed grains to move as well.

## What happens during actual scoop motion?

[Air.cpp](Air.cpp) drives the existing scene DLLs through their public
callbacks. Every run checks the initial positions and radii byte for
byte against the original bed. This is a separate experiment from the
injected groups. [Protocol.h](Protocol.h) specifies both strokes.

- **12 slats** use the [standard 184-frame stroke](../../13-EXAMM-10/Check/Methods.md).
  The scoop then rises to 405 mm and moves horizontally to x = 450 mm,
  fully clear of the tray by frame 354.
- **21 slats** use a stress case with a 175 mm lift. The rising scoop
  oscillates ±15 mm along world x and ±5 mm along z. During the 26-frame
  lift these axes complete two and three cycles respectively. The
  40-frame shake during tipping completes three and four cycles. The
  scoop then withdraws to the same final pose.

Both strokes hold that pose for two seconds. Output frames are 1/60 s
apart. Each observation window begins and ends on a frame at which the
120 Hz and 400 Hz solver clocks coincide. Consecutive intermediate
400 Hz outputs can trail the nominal request by up to 1.667 ms.

| Window | Frames | Motion samples | Support graph frames |
| --- | ---: | ---: | --- |
| Lift | 90–99 | 10 | 90, 93, 96, 99 |
| Raised hold | 102–123 | 22 | 102, 108, 114, 120, 123 |
| Withdrawn hold | 354–474 | 121 | 354, 384, 414, 444, 474 |

A stationary ID stays within 50 µm of its position at the first frame
of the window, in three dimensions, at every motion sample. A frozen
detached ID also lacks a contact path to any support at every graph
sample. A single snapshot of an airborne grain cannot establish a stall.

## Independent support audit

[Inspect.cpp](Inspect.cpp) rebuilds a CPU graph from the full output.
An undirected edge connects each pair with a surface gap of at most
0.20 mm. A separate closest-point calculation checks the floor, rounded
tray sides, tapered scoop rails, rear plate, ribs and every slat. Any
grain within 0.20 mm of these surfaces anchors the entire connected
component. A component can be grounded through the tray, through
the scoop, or through both. Those touching both are assigned to the
tray in the disjoint counts. Detached groups include singletons and
clusters without any such anchor.

The 0.20 mm allowance deliberately grants support across small gaps.
It can miss real stalls where a path transmits no useful force. A
second spatial hash measures each detached grain's surface gap to the
nearest anchored grain or solid. Distances above 5 mm are capped in
the numerical output, with a separate strict greater-than flag. The
1, 2 and 5 mm screens require the clearance to persist at every graph
sample. Between those samples, short contacts can go unobserved.

[Support snapshots](Results/support.csv) include extra checks during tip
and withdrawal. The columns containing `same` compare adjacent graph
endpoints only. [Motion windows](Results/windows.csv) apply the stricter
multi-frame rule. [Selected IDs](Results/frozen.csv) record detached
stationary grains that were initially connected, moved more than 1 mm
from the seed, or stayed over 1 mm clear of supports.

The original bed already has 1,635 disconnected IDs at this tolerance.
After the standard withdrawal, all 1,045 detached frozen IDs in
EXAMM - 9 had their original seed coordinates. In EXAMM - 10, 1,344
of 1,346 did. Two initially supported singletons had moved 9.75 and
22.39 mm and then stayed exactly still for two seconds. Their smallest
sampled gaps to support were 1.708 and 0.766 mm respectively. Neither
reached 75 mm above the floor. In the 21-slat stress case one initially
supported EXAMM - 10 grain remained in place as its support disappeared.
Its measured clearance was 0.341 mm.

The raised 12-slat hold illustrates why clearance matters. EXAMM - 10
had 136 motionless grains above 75 mm. None lacked a path to support
at every check. EXAMM - 11 had 93 such grains with 12 slats and two
with 21 slats. All had support at one or more checks.

**EXAMM - 11 had zero frozen detached grains in all six windows**
across the two strokes. At the end of both withdrawal tests every
grain was connected to the tray under the 0.20 mm criterion. This
does not establish correct force transmission or friction. Each
prescribed path was run once per solver. GPU neighbour order can
vary between repetitions.

## Reproduce

Run from the SIFT project root with the native solver assets built.
Use LLVM-MinGW on x64 Windows, a D3D11 hardware device and Python 3.10
or newer. The fresh folders below require about 3.5 GiB of scratch
space in total. The report archives aggregate data and the small
injected-group traces. Full snapshots stay in scratch.

~~~powershell
$src = 'Approaches/14-EXAMM-11/Air'
$assets = 'Assets/StreamingAssets/Approaches'
$work = 'Checks/Examm11/Air'
New-Item -ItemType Directory -Force $work | Out-Null
foreach ($tool in 'Air','Inspect','Cold') {
    clang++.exe -std=c++20 -O3 -static -Wall -Wextra -municode '-Wl,--threads=1' "$src/$tool.cpp" -ld3d11 -o "$work/$tool.exe"
    if ($LASTEXITCODE) { throw "Build failed for $tool" }
}
function Invoke-SiftAirCheck {
    param([string]$Tool, [string]$Run)
    & "$work/$Tool.exe" $assets "$work/$Run" @args
    if ($LASTEXITCODE) { throw "$Tool failed for $Run" }
}
Invoke-SiftAirCheck Cold ColdPrior prior
Invoke-SiftAirCheck Air Baseline prior
Invoke-SiftAirCheck Air ShakePrior prior shake
Invoke-SiftAirCheck Inspect Baseline
Invoke-SiftAirCheck Inspect ShakePrior
Invoke-SiftAirCheck Cold ColdNew new
Invoke-SiftAirCheck Air New new
Invoke-SiftAirCheck Air ShakeNew new shake
Invoke-SiftAirCheck Inspect New
Invoke-SiftAirCheck Inspect ShakeNew
python -B "$src/Report.py" $work
~~~

The `prior` captures run EXAMM - 9 and EXAMM - 10. The `new` captures
run EXAMM - 11. [Report.py](Report.py) can process the baselines first
and include new measurements as they become available. Without an
input folder it rebuilds the figure and tables from archived CSVs.
It checks shared bed hashes, group IDs, release coordinates, the
pre-impact mask, frame ordering and support partitions. The CPU audit
also tests contact enumeration and surface distances against small
fixtures. No GPU timing claims are made from these captures.
