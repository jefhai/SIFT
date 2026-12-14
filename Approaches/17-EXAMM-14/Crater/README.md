# Crater after sphere removal

The depression partially fills after the original sphere leaves. In EXAMM-13 the former sphere volume regained 46.7% of its original grain-centre count after 500 ms. Replacing the sphere outside the tray gave a similar 46.3%. A sphere left in the tray kept that volume empty. The upper lip contained most of the stationary grains.

[EXAMM-13 readbacks](16-EXAMM-13.txt) · [EXAMM-14 readbacks](17-EXAMM-14.txt) · [Probe](Crater.cpp) · [Runner](Run.ps1)

| Model and condition | Original centres | 50 ms | 100 ms | 250 ms | 500 ms | Stationary shell IDs / total |
|---|---:|---:|---:|---:|---:|---:|
| EXAMM-13, removed | 26,029 | 4,209 | 8,898 | 12,162 | 12,143 | 467 / 2,912 |
| EXAMM-13, moved outside tray | 26,027 | 3,851 | 8,707 | 12,054 | 12,042 | 462 / 2,935 |
| EXAMM-13, left in place | 26,020 | 0 | 0 | 0 | 0 | 366 / 2,924 |
| EXAMM-14, removed | 26,039 | 889 | 2,975 | 7,852 | 10,485 | 396 / 2,313 |

## What stayed still

The EXAMM-13 removal run left 467 of 837 upper shell grains at identical positions in every sample. No lower shell grains did so. EXAMM-14 left 396 of 878 upper shell grains at identical positions and likewise none of the lower shell. In the EXAMM-13 run, 301 stationary grains started with candidate supports only on the outward side.

The solver rechecks quiet groups at least every 16 steps (40 ms). During a check an eligible lower neighbour within a 0.176807 mm gap with an upward normal component above 0.00709 can supply positive support evidence. A quiet particle with support can skip decoding and return zero motion. A single nearly horizontal neighbour can qualify, with no test for force balance. The probe reconstructed this geometry at the instant of removal. It cannot identify the internal airborne flag or read a particular branch decision. Every stationary shell grain in the removal runs had at least one candidate support by geometry. In EXAMM-13, 35 of the 48 shell grains whose eligible normals were all at most 0.45 in the vertical direction stayed exactly still.

These observations are consistent with overly permissive support detection at a steep lip. They do not demonstrate an inactive gravity model or a remaining invisible sphere. Friction can also sustain a real depression. No measured material response establishes the correct refill fraction here.

## Method

Each run starts from the same 1,850,398-ID bed on an RTX 5070 Ti. The probe repeats the standard vertical impact from the [EXAMM-13 interactive check](../../16-EXAMM-13/Impact/Check.cpp). It advances the bed for 20 samples (50 ms), then advances another 205 samples (512.5 ms) with the sphere. At sample 225 the sphere is at the floor. This is the baseline readback, designated time zero. The probe then switches to a raised scoop, replaces the sphere far outside the tray, or leaves it active. The fixed volume for all counts including the original bed is the sphere of radius 32 mm at the baseline location. No grain centres occupied that volume at time zero. This measure counts centres, so it does not estimate mass or partial overlap.

The shell comprises grain centres at least 10 mm above the floor whose surfaces are within 0.30 mm of the sphere or penetrating it. The upper subset is above the sphere centre. The probe follows these IDs for 200 more solver samples at 400 Hz. It reads positions every 25 ms. Exact stillness means no observed position change across those 20 readbacks. Motion between readbacks could go undetected. Each condition uses one run. GPU reduction order can vary, and the sphere can settle at slightly different coordinates.

Group 0 contains all shell grains. Groups 1 through 3 classify initial lower-neighbour geometry as no candidate, solely shallow candidates, or at least one normal above 0.45 vertically. Group 4 has lower candidates with none on the inward side. Group 5 is the upper subset. Empty groups are omitted. Distances in the logs are in millimetres unless the field states otherwise.

## Run

From the project root, use PowerShell, LLVM-MinGW and the built player assets. The script builds the probe against the shared EXAMM-13 test harness in a separate output folder.

~~~powershell
./Approaches/17-EXAMM-14/Crater/Run.ps1 -Root . -Work D:/CraterCheck -Compiler clang++.exe
~~~
