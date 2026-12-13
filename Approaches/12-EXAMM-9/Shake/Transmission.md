# Does the scoop’s motion reach distant grains?

![Signed displacement of matched grains after mirrored scoop pulses](Transmission.svg)

EXAMM - 9 shows a small directional response among grains that stayed
at least 5 mm from the scoop in our sampled histories. In this group,
the **mean is 0.00744 mm with 12 slats and 0.02595 mm with 21 slats**
at 100 ms. The median is zero in both cases. The response is uneven.
Within 12 mm of the scoop centreline, the means drop to 0.00011 and
0.00272 mm. Compact TRACE also has zero medians and larger means.
A larger response alone cannot establish physical accuracy.

Restricting both slat settings to the same 6,350 IDs reduces the
21-slat EXAMM - 9 mean to 0.01350 mm. The 12-slat mean stays at
0.00744 mm. Which grains pass the clearance screen matters when
comparing the two openings.

## Signed response after 100 ms

P and N are displacements after opposite pulses. H is displacement
during a stationary hold. The mean and median use (P − N)/2. The last
column counts grains that follow **both** pulses by more than 0.05 mm
relative to the hold.

| Slats | Solver | Shared IDs | P − H (mm) | H − N (mm) | Mean (mm) | Median (mm) | Both >0.05 mm |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12 | Grain GPU | 6,354 | 0.02416 | 0.01256 | 0.01836 | 0.00801 | 10.92% |
| 12 | Compact TRACE | 6,354 | 0.06311 | 0.05274 | 0.05793 | 0.00000 | 0.22% |
| 12 | EXAMM - 9 | 6,354 | 0.00863 | 0.00625 | 0.00744 | 0.00000 | 0.03% |
| 21 | Grain GPU | 10,823 | 0.01852 | 0.02132 | 0.01992 | 0.00589 | 3.44% |
| 21 | Compact TRACE | 10,823 | 0.13698 | 0.12126 | 0.12912 | 0.00000 | 2.61% |
| 21 | EXAMM - 9 | 10,823 | 0.02510 | 0.02681 | 0.02595 | 0.00000 | 1.16% |

## Sensitivity to the clearance screen and initial depth

Every value below is a mean signed displacement in mm **at 100 ms**, including the group required to stay clear for 200 ms.

| Slats | Group | IDs | Grain GPU | Compact TRACE | EXAMM - 9 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 12 | Before clearance screen | 16,637 | 0.21083 | 0.16274 | 0.13675 |
| 12 | Shared across both slat settings | 6,350 | 0.01834 | 0.05796 | 0.00744 |
| 12 | Clear over the full 200 ms | 3,164 | 0.01463 | 0.05973 | 0.00730 |
| 12 | Initial height below 11 mm | 252 | 0.01584 | 0.09862 | 0.01451 |
| 12 | Initial height at least 14 mm | 4,191 | 0.02082 | 0.05242 | 0.00655 |
| 12 | 4–7 initial neighbour hops | 1,449 | 0.00735 | 0.06091 | 0.00766 |
| 12 | At least 8 initial neighbour hops | 4,875 | 0.02175 | 0.05729 | 0.00737 |
| 21 | Before clearance screen | 16,637 | 0.05692 | 0.20388 | 0.17322 |
| 21 | Shared across both slat settings | 6,350 | 0.01412 | 0.10038 | 0.01350 |
| 21 | Clear over the full 200 ms | 10,668 | 0.01976 | 0.12896 | 0.02560 |
| 21 | Initial height below 11 mm | 1,496 | 0.02993 | 0.18943 | 0.05848 |
| 21 | Initial height at least 14 mm | 5,176 | 0.01626 | 0.09504 | 0.01443 |
| 21 | 4–7 initial neighbour hops | 4,482 | 0.02276 | 0.15346 | 0.03572 |
| 21 | At least 8 initial neighbour hops | 6,304 | 0.01797 | 0.11222 | 0.01904 |


## How to read the paired measurements

[The pulse experiment](Transmission.cpp) moves material from the upper
100 × 100 mm part of the bed. We choose grains whose bottom is at least
33 mm above the original floor and transfer those 35,812 original IDs
rigidly into the raised scoop. Their combined mass is 159.229 g and the
highest centre is 19.09 mm above the slat plane. The surrounding bed
and its remaining IDs stay in the tray. The complete seed is byte-identical
across all DLLs and both slat settings. All scenes start with zero motion.

The [equal-load test](Equal.md) uses a shallower section for drainage.
Here we use a deeper section and a single transverse pulse to study
motion through the material. The 2.5 mm upward wake takes two 120 Hz
intervals, followed by one of three independent branches.

- Hold the raised scoop still for 200 ms.
- Move 9 mm along the local positive x axis in four equal intervals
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

At every 1/120 s output through the selected time, including the wake,
the screen tests a conservative volume. It treats the entire slatted
floor and centre rib as a solid plane and extends the side walls and
back upward. It also excludes the open lip. For centre q in local
millimetres and radius r, the available clearance is
min(qᵧ, 53 − |qₓ|, 64 − |q_z|) − r. The screen requires this clearance
to exceed **5 mm plus half the observed relative travel** over each
interval. It checks the earlier and later grain positions in both the
earlier and later tool poses. This includes the previous grain with the
new pose used by the [surface features](../Features.h). The margin exceeds
the 4 mm cutoff for direct surface travel and normal inputs.

The primary `common100` cohort is the intersection of qualifying IDs
over all nine trajectories per slat setting through 100 ms. Each curve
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

Use a fresh workspace output for each invocation. All copies of scenario
assets and particle tracks stay under the output directories. The
[analysis](Transmission.py) requires NumPy. It validates bed hashes and
particle identities before computing intersections. Running without
arguments redraws the figure from the archived measurements.

```powershell
$src = 'Approaches/12-EXAMM-9/Shake'
$assets = 'Assets/StreamingAssets/Approaches'
$work = 'Checks/Examm9/Transmission'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -static -municode '-Wl,--threads=1' "$src/Transmission.cpp" -ld3d11 -o "$work/Transmission.exe"
if ($LASTEXITCODE) { throw 'Pulse build failed' }
& "$work/Transmission.exe" $assets "$work/Baseline5" prior
if ($LASTEXITCODE) { throw 'Baseline pulses failed' }
& "$work/Transmission.exe" $assets "$work/New5" new
if ($LASTEXITCODE) { throw 'New pulses failed' }
python -B "$src/Transmission.py" "$work/Baseline5" "$work/New5"
```

The native scratch CSV summarizes individual solver cohorts. The
[cross-model table](Transmission.csv) uses the per-ID traces directly.
[Input hashes](TransmissionInputs.csv) identify those traces and the
prepared bed. Parallel contact ordering can vary between executions.
