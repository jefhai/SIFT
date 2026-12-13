# Learning from moving panels

Can the learner predict motion near a moving surface when its shape and
path change together? These ten offline experiments use plain plates,
ramps, parallel strips and square perforations. The training path never
uses the player scoop. Each case starts with all 1,850,398 grains in the
same packed bed. The [manifest](Inputs/manifest.csv) records the ten
inputs, split, checksums, crop coverage, lift and release measurements.

## What the labels measure

[Capture.cpp](Capture.cpp) reuses the archived [Grain solver](../../02-Grain/README.md)
and replaces its scoop and wake region with [Panels.hlsl](Panels.hlsl) in
a separate build. The shader tests spheres against moving oriented boxes,
including edges, using velocity relative to the panel at the grain.
The solver uses 9.80665 m/s² gravity, mass ratios proportional to radius
cubed, grain friction 0.56 and panel friction 0.38. It predicts motion and
resolves contacts once per 1/480 s tick. The entire bed participates in
the spatial index, with Grain's normal sleeping and waking rules.

The labels describe this numerical teacher. Limited overlap corrections,
velocity caps, damping and sleep thresholds affect the trajectories.
The teacher does not integrate grain spin or resolve individual angular
contact histories. Physical calibration and comparison against a higher
resolution solver remain separate tests.

Each case lasts 1.2 s. Samples 0–10 are stationary. The panel descends
through sample 36 and pushes through 63, then rises for 23–42 samples,
holds for nine and tips over 18 to let grains fall away. The steepest
upward centre speed in training is 0.2954 m/s. The lowest panel corner
across all ten experiments clears the tray floor by 5.167 mm.

| Split | Input numbers | What changes |
| --- | --- | --- |
| Train | 001–006 | Plain lift, oblique push, fast slats, four holes, turning ramp, wide slots |
| Validation | 007–008 | Crosswise push and pivoting six-strip panel |
| Test | 009–010 | Turning nine-hole panel and deep reverse tilt |

The split holds out combinations of panel geometry and motion. All
experiments share one initial packing. Some observation regions intersect.
Of the tracks that move more than 1 mm from the seed at least once, 1,421
in case 009 and 3,321 in 010 have an ID also recorded somewhere in a
training crop. These tests cannot establish generalization to a fresh bed.

## Files and coordinates

Each indexed folder in [Inputs](Inputs) has the panel description, poses
and per-sample audit. Distances use metres unless the header gives another
unit. Each `input.json` lists `crop_xz` as minimum and maximum x followed
by minimum and maximum z. Each box has a local centre xyz followed by
three half-extents. For a local point, rotate by pitch about x, then by
yaw about y, then translate by xyz. Angles use radians. Linearly interpolate
the five pose components to get the intermediate ticks. Row zero of
`pose.csv` after the header is the initial pose.

Selection uses a 68 × 68 mm square in the original bed and follows those
same grain IDs even when they leave the square. There are 49,825–50,002
tracks per case and 145 samples spaced four ticks apart. Raw files use
little-endian, row-major arrays with no header. Let N be the case's
`grains` value. The generator writes these files only to the capture area.

| File | Type and shape | Meaning |
| --- | --- | --- |
| `ids.bin` | uint32 [N] | Zero-based permanent ID in the full bed |
| `particles.bin` | float32 [145, N, 4] | World x, y, z and radius, with y up |
| `pose.bin` | float32 [145, 5] | x, y, z, pitch, yaw, also recoverable from `pose.csv` |
| `valid.bin` | uint8 [145, N] | One when no omitted grain centre is closer than 4 mm at this sample |

The mask rebuilds the full spatial index after integration and queries
the current neighbourhood of each selected ID. It certifies 58,128,784
of 72,344,850 observations at the recorded instant. A sequence requiring
complete neighbours should check every relevant sample. Intervening ticks
and interactions beyond 4 mm are outside this guarantee.

The per-case `audit.csv` counts all crop IDs above 55 and 70 mm by centre
height, IDs displaced over 1 mm from their initial centre, and valid
neighbourhoods. In case 009 the count above 55 mm peaks at 2,550 and
ends at 84. In case 010 it peaks at 1,104 and ends at four. Height gives
a lift and fallout indicator, including airborne grains.

## Reproduce

Run from the project root with Windows, hardware D3D11, LLVM-MinGW and
Python with NumPy. Allow about 1.25 GB for raw files. Use fresh capture
and evidence directories for each run.

```powershell
$src = 'Approaches/11-EXAMM-8/Teacher'
$data = 'Checks/Teacher8'
$bed = 'Assets/StreamingAssets/Approaches/02-Grain/Bed.bin'
New-Item -ItemType Directory -Force $data
clang++.exe -std=c++20 -O3 -static -Wall -Wextra -municode '-Wl,--threads=1' "$src/Capture.cpp" -ld3d11 -ld3dcompiler_47 -o "$data/Capture.exe"
& "$data/Capture.exe" $src $bed $data
python -B "$src/Verify.py" --data $data --bed $bed --out Checks/Teacher8Evidence
```

[Verify.py](Verify.py) checks the seed SHA-256, ID selection, bitwise
initial rest, finite samples, unchanged radii, per-frame displacement and
lift counts, mask totals and panel clearance. It checks 128 initial masks
per case by direct distance tests against excluded grains. The export
includes losslessly round-trippable float32 poses and SHA-256 digests of
the four arrays. The hashes identify this capture. GPU atomics can change
neighbour order and floating-point sums in a new run.
