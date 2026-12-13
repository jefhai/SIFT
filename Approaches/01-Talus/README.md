# 01 · Talus

Talus spends most of its CPU time on the clay disturbed by the scoop. The resting bed stores the full 8.358 kg as a field of local depths. Each grain in the basket has a size class and a mass. Each grain leaving the basket also has a 3D position and velocity.

To compare two settings, make a shallow forward pass, lift the scoop until it clears the bed and hold it level. At 5 slats the open channels are 15.17 mm wide. At 23 they are 1.54 mm wide, so the larger sizes remain in the scoop. Tip the lip down to empty it.

## Research behind this approach

- [Tray dimensions, density and sieve data](../../Documentation/Measurements.md) give a 50 mm fill and approximately 1.85 million physical granules. Talus draws its seven size classes by estimated **number** fraction. Using sieve mass fractions directly would overrepresent large grains.
- [Beneš et al., *Granular Material Interactive Manipulation*](https://cs.purdue.edu/homes/bbenes/papers/Benes06WSCG.pdf) describe tool displacement and slope relaxation in a height field. Talus uses these two operations to make grooves and collapse their sides. [Leach and Marais](https://pubs.cs.uct.ac.za/id/eprint/943/1/WSCG.pdf) motivate changing the representation where tools disturb a granular bed.
- [Thomas and Durian, Table I](https://link.aps.org/accepted/10.1103/PhysRevE.87.052201#page=4) measured a 33.6° draining angle for Ottawa sand. Their slit experiments show that grain shape and tilt affect clogging. Talus uses a slope threshold of 0.675, approximately 34°, as a **dry granular proxy**. No matching angle measurement was available for the reference bentonite.
- [Benyamine et al., *Discharge flow of a bidisperse granular media from a silo*](https://doi.org/10.1103/PhysRevE.90.032201) discuss rectangular slit geometry. The tracking of aperture size relative to particle diameter and the long-slit discharge scaling below draw on granular hopper research. A moving scoop differs from a stationary silo, so the fitted constants do not establish a measured sifting time.

## Native solver

The DLL exports `Create`, `Step`, `Read`, `Mass` and `Destroy` with the [common native layout](../Shared.h). Each instance owns its buffers and random seed. The step interpolates the tool pose over intervals of at most 1/240 s. A single call accepts at most 125 ms to bound recovery after a pause.

1. **Displacement.** A 160 × 112 grid represents the 500 × 350 mm bed at 3.125 mm spacing. The rounded boundary is sampled at column centers. Column areas are normalized to the analytic tray area. The scoop cuts through the bed, fills local stacks and pushes excess material around its walls. The solid floor footprint prevents avalanches into occupied space.
2. **Mass transfer.** A spherical grain of radius r removes a bulk volume of 4πr³/(3 × 0.60) from the bed. The same volume is restored on landing. This accounts for pore space exactly once. The 26 × 32 basket grid transfers whole grains under effective gravity, including filtered scoop acceleration. Shaking can expose finer grains trapped behind larger grains.
3. **Sifting.** For N slats the pitch is 109/(N+1) mm and the clear width is pitch − 3 mm. For diameter D the available span w is max(0, clear width − D). The nominal downward transport speed is 0.58 × (w/pitch) × √(g w), using metres and seconds. Tilt, agitation and bed clearance modify that speed. Local accumulated time pays for each whole grain released. The exit coordinates respect grain radius, slat edges, the 5 mm transverse brace, heel and lip.
4. **Flight and settlement.** Release inherits the scoop's translation and rotation. Ballistic motion uses 9.80665 m/s² with dissipative reflection at the rounded walls and up to one small bed bounce. Bed cells exchange equal volumes along four axial and four diagonal directions when their slope exceeds the threshold. Concentrated displacement above 89 mm is spread over nearby available columns to suppress spikes from the grid discretization.
5. **Drawing.** Two stable jittered layers sample the bed surface with bilinear interpolation. They contribute no extra mass. The resulting roughly 321,000 samples are cached while the bed rests. Up to 360,000 additional basket and airborne grains fit in the shared rendering buffer. Reaching that limit diverts extra material around the scoop.

## Checks and calibration

From this folder with MinGW-w64 g++ on the path, run the standalone native checks in PowerShell.

```powershell
g++ -O3 -std=c++17 -Wall -Wextra -static tests/test.cpp -o "$env:TEMP\Sift-Talus-test.exe"
& "$env:TEMP\Sift-Talus-test.exe"
```

The [test program](tests/test.cpp) checks every slat count against each grain size, opens the slots under a supported coarse grain, then performs three 210-frame scoop, lift and dump passes. The passes use seed 29 at 60 Hz. The retained mass is sampled 0.73 s after the lift finishes.

| Slats | Gap | Retained | Peak in flight | Mean native step and read |
|---:|---:|---:|---:|---:|
| 5 | 15.17 mm | 8.6 g | 10,166 | 1.17 ms |
| 13 | 4.79 mm | 13.7 g | 13,858 | 0.98 ms |
| 23 | 1.54 mm | 265.0 g | 4,896 | 1.18 ms |

One local run used a Ryzen 7 9800X3D and MinGW-w64 GCC 15.1 with the flags above. These timings exclude Unity, GPU transfer and rendering. Peak total mass drift was below 6 × 10⁻¹³ kg. These checks verify accounting and the direction of the slat effect. Real retention and flow would need a weighed trial with a known litter and corresponding scoop.

## Fidelity limits

The bed has one depth at each position and cannot sustain overhangs. Size classes are sampled again on excavation, so the bed does not preserve segregation history. The basket uses local stacks and a discharge law in place of grain contact forces. Released grains interact with the bed and tray walls, with no midair pair contacts or recapture by a moving scoop. The tray confines all material, even above the rim. Grain shape, friction, impact losses and discharge constants remain approximations. The model is for dry litter only.
