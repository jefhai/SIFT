# Motion beyond direct scoop contact

**EXAMM - 10 DEM transmitted a larger average lateral response than
EXAMM - 9. Most interior grains still showed no change in signed
displacement when the pulse reversed.** The strongest response was
away from the centreline. It depended on slat spacing and which grains
stayed clear of the scoop.

![Matched lateral response under opposite scoop pulses](Transmission.svg)

[Paired measurements](TransmissionTables.md) · [Full time series](Transmission.csv) · [Distribution](TransmissionDistribution.csv) · [Input hashes](TransmissionInputs.csv)

This test asks whether moving the scoop changes the lateral motion of
interior grains. We compare a stationary hold with two opposite pulses.
Only IDs that pass the same geometric screen in all four solvers
contribute to the main comparison. A larger response alone cannot
establish physical accuracy.

## What reached the interior after 100 ms?

The 12-slat screen retained 7,271 IDs. The EXAMM - 10 mean signed
response was **35.74 µm**, compared with 6.93 µm for EXAMM - 9,
49.88 µm for compact TRACE and 18.64 µm for Grain GPU. With 21 slats,
the 10,416 qualifying IDs gave **86.93 µm** for EXAMM - 10, 19.71 µm
for EXAMM - 9, 118.58 µm for compact TRACE and 21.49 µm for Grain GPU.

The starting location matters. Here are EXAMM - 10 mean responses in
micrometres, using the same within-basket groups as the first chart.

| Initial location | 12 slats | 21 slats |
| --- | ---: | ---: |
| More than 12 mm left of centre | 61.63 | 128.57 |
| Within 12 mm of centre | 0.00 | 0.01 |
| More than 12 mm right of centre | 49.30 | 136.26 |
| At least 14 mm above the slats | 41.36 | 119.01 |
| At least eight initial neighbour links from a support | 41.59 | 112.02 |

The last two rows overlap the lateral groups. Even grains initially
many links from a slat can sit near the advancing side wall. The
almost absent centreline response makes it difficult to infer that
the pulse travelled uniformly upward through the bed.

## The same grains under both slat settings

![Signed mean, median and share following both pulses on identical IDs](TransmissionBands.svg)

The first chart matches grains across solvers for each slat count.
This second comparison keeps the intersection **across both slat
counts as well**, leaving 7,148 IDs in every row. Fifty
micrometres equals 0.05 mm, about 2.5% of a 2 mm grain diameter.
The white dot shows the median response. A high mean alongside a
near-zero median can be driven by a minority of moving grains.
The right column counts only grains that follow the positive pulse
and also follow the negative pulse relative to the hold.

On this fixed group, EXAMM - 10 has a **zero median** in both baskets.
With 12 slats it produced the same lateral displacement under both
pulses for 5,791 of 7,148 IDs. With 21 slats the count was 5,761.
Equal displacement across branches can include motion common to both.
The 72 grains with the largest absolute responses contributed 26.8%
and 20.9% of total absolute response respectively.

With the wider 12-slat openings, **zero** EXAMM - 10 grains passed
the two-direction test. With 21 slats, **eight** passed. Compact TRACE
had 15 and 65. Grain GPU had 880 and 178. These counts show why
comparing mean response alone can hide different behaviour. Each
threshold is a diagnostic choice with no experimental calibration.

The 12-slat mean is sensitive to how long clearance is required. If
grains must remain clear through 200 ms, only 2,164 IDs qualify and the
EXAMM - 10 response measured at 100 ms falls from 35.74 to 9.24 µm.
For 21 slats, 9,912 qualify and the mean falls from 86.93 to 82.06 µm.
This stricter screen selects a different population at the same time.

## How to read the paired measurements

[The pulse experiment](Transmission.cpp) moves material from the upper
100 × 100 mm part of the bed. We choose grains whose bottom is at least
33 mm above the original floor and transfer those 35,812 original IDs
rigidly into the raised scoop. Their combined mass is 159.229 g and the
highest centre is 19.09 mm above the slat plane. The surrounding bed
and its remaining IDs stay in the tray. The complete seed is byte-identical
across all DLLs and both slat settings. All scenes start with zero motion.

The [earlier equal-load test](../../12-EXAMM-9/Shake/Equal.md) uses a shallower section for drainage.
Here we use a deeper section and a single transverse pulse to study
motion through the material. The same 2.5 mm upward wake takes 25 ms
in each independent run. This aligns the 120 Hz and 400 Hz clocks
at pulse onset.

- Hold the raised scoop still for 200 ms.
- Move 9 mm along the local positive x axis in 16 equal input ticks
  at 0.27 m/s, then hold.
- Repeat toward negative x. Both pulses begin at the same post-wake time.
  The whole scoop translates. An approaching side wall, the slats and
  the ribs can all excite neighbouring grains.

For one permanent ID, let H, P and N be its world displacement along the
fixed initial local x axis since the end of the wake in the hold, positive
and negative branches. Subtract the hold to get P − H and H − N.
The signed response is their average, (P − N)/2. Positive means following
the pulse. The two hold contrasts are shown individually because the hold
cancels algebraically in the average. The bidirectional percentage requires
**both** contrasts to exceed 0.05 mm for the same ID. Rates are descriptive,
without a significance threshold. Means weight IDs equally. The CSV also
contains medians, mass-weighted means, signed finite-difference speed,
hold RMS and half the RMS difference in the paired initial x positions.

## How the screen excludes the scoop

The initial group uses the same 16,637 IDs before treatment. Centres
satisfy |x| ≤ 35 mm, |z| ≤ 47 mm and bottom height ≥ 5 mm above the
slats in the original scoop frame. Direct interaction can occur later
in this fixed group, so its aggregate is reported separately.

At every 1/480 s input tick through the selected time, including the wake,
the screen tests a conservative volume. It treats the entire slatted
floor and centre rib as a solid plane and extends the side walls and
back upward. It also excludes the open lip. For centre q in local
millimetres and radius r, the available clearance is
min(qᵧ, 53 − |qₓ|, 64 − |q_z|) − r. The screen requires this clearance
to exceed **5 mm plus half the observed relative travel** over each
interval. It checks the earlier and later grain positions in both the
earlier and later tool poses. This includes the previous grain with the
new pose used by the [surface features](../Features.h). It repeats this test
against the first state of the current four-tick block. The margin exceeds
the 4 mm cutoff for direct surface travel and normal inputs.

The primary `common100` cohort is the intersection of qualifying IDs
over all twelve trajectories per slat setting through 100 ms. Each curve
uses that same set from step 0 onward. `common200` further requires
eligibility through 200 ms. `both100` and `both200` intersect the groups
across both slat settings as well. The CSV includes a SHA-256 digest of
the sorted little-endian uint32 IDs of each group. `own100` and `own200`
are diagnostic single-solver groups and can contain different IDs.

The initial graph connects grains with no more than 0.20 mm of surface
separation. A breadth-first search starts at grains within 0.20 mm of
a bar or the centre brace. The crop is initially clear of the other
surfaces. A hop counts one edge in this initial graph. Unlinked grains
have a separate group. Height, hop and lateral strata all subdivide the
common 100 ms group. Height uses the initial local centre. Lateral bands
split at x = ±12 mm.

## How a neighbour can pass on motion

In the [EXAMM - 10 full-bed shader](../BedContacts.hlsl) a grain first
sees its own recent displacement, a coarse maximum from nearby cells
and motion of a nearby surface. An active grain can then read its
neighbours' weighted mean displacement. The recurrent model proposes
motion and two message layers refine the proposal. A grain that fails
either activation test has its displacement and memory cleared for
this transition. A visible response can therefore depend on both the
network and how often its neighbours activate it.

For example, the [DEM thresholds](../Train/DEM/bed.json) allow a
stationary grain outside direct surface range to pass the two tests
when the nearby maximum exceeds 0.1637 mm and the weighted mean
exceeds 0.0450 mm over a 2.5 ms transition. The
[calibration script](../Train/Bed.py) measured 21.14% recall on
12,761 selected training examples of an initially quiet grain receiving
motion. That statistic uses the local test only. The pulse benchmark
checks what the complete runtime does, including the coarse test.
The two percentages have different denominators.

## Common sample times

Inputs advance in 1/480 s increments for all four DLLs. The EXAMM - 10
DEM DLL interpolates the commanded pose at each 400 Hz transition.
The host verifies the accumulated sample count at every callback. The
paired differences use only the instants at which all four solvers have
finished the same duration, every 12 input ticks or 25 ms. Relative to
the end of the wake, step 4 is 100 ms and step 8 is 200 ms. The vertical
line in the figure marks the end of the 33.3 ms pulse. The line segments
between markers are visual guides. The finite-difference speeds in the
CSV cover 25 ms.

All four solvers are rerun. The wake duration, monitoring interval and
intersection across models differ from the
[earlier three-solver protocol](../../12-EXAMM-9/Shake/Transmission.md).

## Limits

Matching IDs removes between-solver composition differences inside a
group. The clearance screen still selects trajectories using later
positions, which can favour paths with less motion. The fixed and
200 ms groups expose sensitivity to this selection. A conservative
endpoint and straight-segment test cannot rule out unrecorded nonlinear
excursions or all internal solver operations between samples. Indirect
responses can include wake logic, activity masks, motion passed through
multiple contacts or rearrangement of supports. An initial graph distance
does not establish the actual path of a force. The protocol measures one
packing, one pulse magnitude and one run per condition. No external
physical measurements establish which response is most accurate.

## Reproduce

Run from the SIFT project root on Windows. Use a fresh workspace output
for each invocation. Four copied bed files, eight compact traces and
the DLLs and shaders occupy about 156 MiB. The
per-tick full-bed readbacks stay in RAM. The
[analysis](Transmission.py) requires NumPy. It validates bed hashes and
particle identities before computing intersections. Running without
arguments redraws the figure from the archived measurements. The
[second chart](TransmissionBands.py) redraws from the same CSV with
the Python standard library. Passing `--tracks` also checks the raw
trace hashes and regenerates the distribution table with NumPy.

```powershell
$src = 'Approaches/13-EXAMM-10/Shake'
$assets = 'Assets/StreamingAssets/Approaches'
$work = 'Checks/Examm10/Transmission'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -static -municode '-Wl,--threads=1' "$src/Transmission.cpp" -ld3d11 -o "$work/Transmission.exe"
if ($LASTEXITCODE) { throw 'Pulse build failed' }
& "$work/Transmission.exe" $assets "$work/Pulses" all
if ($LASTEXITCODE) { throw 'Paired pulses failed' }
python -B "$src/Transmission.py" "$work/Pulses"
if ($LASTEXITCODE) { throw 'Pulse analysis failed' }
python -B "$src/TransmissionBands.py" --tracks "$work/Pulses"
```

Alternatively, run `prior` for Grain, compact TRACE and EXAMM - 9, then
`new` for EXAMM - 10 DEM. Pass both output directories to the Python
script in that order and supply both folders after `--tracks` for the
distribution. Split runs must share the same build and protocol.

The native scratch CSV summarizes individual solver cohorts. The
[cross-model table](Transmission.csv) uses the per-ID traces directly.
[Input hashes](TransmissionInputs.csv) identify those traces and the
prepared bed. Parallel contact ordering can vary between executions.
