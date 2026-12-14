# Litter tests for EXAMM‑14

**On the equal-load lift, the extended fit reduced position error by 5.15% relative to EXAMM‑13. The scripted scoop took 9.56% more GPU time per frame.** The error remains well above the compact TRACE baseline, and the lift profiles still show drainage and upward motion after the scoop stops.

These tests exercise the [432-update checkpoint](../Train/README.md) in EXAMM14.dll, alongside the unchanged EXAMM13.dll. They measure synthetic granular motion in the litter scene. They are separate from the public Sand experiments and from inference with the authors’ TRACE weights. The timings exclude Unity rendering and the optional interactive sphere.

## Full bed on an RTX 5070 Ti

The [timing harness](Trial.cpp) uses the EXAMM‑13 stroke for all 1,850,398 grains from a common 8.357807 kg bed. The three paired repeats used orders 13→14, 14→13 and 14→13. Each repeat contains 184 frames with eight 480 Hz input ticks per frame and 1,226 actual 400 Hz solver updates in total. D3D11 timestamps enclose each frame’s dispatch and display-buffer copy. All frame times are retained. The ± values give the population standard deviation of the three trial means. The mass and overlapping-pair count are means of three snapshots at frame 101.

| Model | GPU ms/frame ↓ | Mass above 75 mm | Overlapping pairs | Largest sampled count over 50% overlap |
|---|---:|---:|---:|---:|
| EXAMM‑13 | 17.849 ± 0.040 | 282.57 g | 3,872,136 | 378 |
| EXAMM‑14 | 19.556 ± 0.229 | 302.73 g | 3,782,324 | 294 |

[Trial means](Results/Timing/summary.csv) · [GPU frames](Results/Timing/frames.csv) · [Host times and device ticks](Results/Timing/host.csv) · [Contact readbacks](Results/Timing/quality.csv)

The severe-overlap column uses the maximum over all 13 readbacks per model. The first repeat checks seven frames and the others check three. A severe pair has centre separation less than half the sum of its radii. No readback found a tray penetration above 1 µm. Conditions between readbacks are unknown. The number of active grains may differ even when the architecture is fixed. These timings characterize one motion path on one system.

## Equal-load vertical lift

A [separate capture](Equal.cpp) uses the [EXAMM‑13 reference protocol](../../16-EXAMM-13/Reference/README.md). It relocates 144 known IDs to two initial arrangements on the same solid crossbar while retaining the other 1,850,254 grains. Every arm receives the same 0.648153 g payload. Four moving cases combine the two arrangements with 130 and 260 mm/s. We compute the Euclidean RMSE over every tracked ID and every noninitial sample, then average the four cases equally. Departing grains stay in the score.

| Model | Position RMSE ↓ | Mass at stop | Mass 100 ms later | Mean lift mass with over 10% overlap |
|---|---:|---:|---:|---:|
| Independent DEM | 0 mm | 0.648 g | 0.648 g | 0.00% |
| Local compact TRACE | 4.457 mm | 0.647 g | 0.646 g | 4.98% |
| EXAMM‑13 | 20.952 mm | 0.515 g | 0.475 g | 1.51% |
| EXAMM‑14 | 19.873 mm | 0.517 g | 0.483 g | 1.43% |

[Scoring](Report.py) · [Means](Results/Equal/summary.csv) · [Cases](Results/Equal/cases.csv) · [Per-frame errors](Results/Equal/frames.csv) · [Drainage](Results/Equal/drainage.csv) · [DEM sensitivity](Results/Equal/refinement.csv) · [Binary hashes](Results/Equal/binaries.csv) · [Trajectory hashes](Results/Equal/hashes.csv)

The two stationary controls had errors below 0.0001 mm for every model. A 30% improvement over the local TRACE lift requires 3.120 mm or less. The shared initial IDs and idealized columns limit the independence and physical interpretation of the results. The reference is a numerical DEM model with no calibration to measured litter.

## Changing the scoop

Each [lift](Lift.cpp) uses one run per model and configuration. [Automatic 12- and 21-slat lifts](Results/Automatic.csv) use eight ticks per frame and a tilted deck. The [17-slat lift](Results/Level.csv) uses six ticks and a level deck. Mass is the sum of grain masses above the deck in the aligned basket footprint. The two paths differ in both pose and sampling rate, so comparing 17 with the other slot counts cannot isolate the effect of slots.

| Slots | EXAMM‑13 at stop | EXAMM‑14 at stop | EXAMM‑13 at +400 ms | EXAMM‑14 at +400 ms |
|---|---:|---:|---:|---:|
| 12 | 210.37 g | 235.85 g | 46.21 g | 63.83 g |
| 17 | 300.48 g | 288.13 g | 201.42 g | 175.45 g |
| 21 | 359.60 g | 326.72 g | 332.84 g | 284.13 g |

EXAMM‑14’s 17-slat profile shows the 95th percentile of pile height increasing from 30.81 to 37.59 mm during the first 100 ms after stopping. Above-deck mass fell from 288.13 to 251.95 g in that interval. A higher visible pile is therefore compatible with a smaller load. These profile tests have no external trajectory target, and greater pickup alone does not establish greater accuracy.

## Reproduction

From the EXAMM‑14 folder use Windows, a D3D11 GPU, LLVM-MinGW, PowerShell 7, Python 3.10 or newer and NumPy. The standard library alone suffices to validate the archived frame counts, simulation clock, raw GPU timestamp arithmetic, aggregate times, equal-load RMSE and lift profiles.

~~~powershell
python.exe -B Bench/Summarize.py Bench/Results
~~~

To collect fresh data, build the native assets in SIFT first. Choose a fresh scratch folder outside the repository. Keep the GPU otherwise idle during the timing run.

~~~powershell
$w = 'D:/Litter14'
$assets = (Resolve-Path '../../Assets/StreamingAssets/Approaches').Path
./Bench/Build.ps1 -Out "$w/Bin"
& "$w/Bin/Trial.exe" $assets "$w/Timing" focus3
& "$w/Bin/Reference.exe" "$assets/05-TRACE/Bed.bin" "$w/DEM"
& "$w/Bin/Equal.exe" $assets "$w/DEM" "$w/Capture"
python.exe -B Bench/Report.py "$w/DEM" "$w/Capture" "$w/Equal"
foreach ($name in 'EXAMM14','EXAMM13') {
    & "$w/Bin/Lift.exe" $assets "$w/Level/Runs" $name 17 level 0 1 6
}
foreach ($slots in 12,21) {
    foreach ($name in 'EXAMM13','EXAMM14') {
        & "$w/Bin/Lift.exe" $assets "$w/Automatic/Runs" $name $slots auto 0 1 8
    }
}
foreach ($kind in 'Level','Automatic') {
    python.exe -B "$w/Bin/Profile.py" "$w/$kind/Runs"
    Copy-Item -LiteralPath "$w/$kind/profile.csv" -Destination "$w/$kind.csv"
}
python.exe -B Bench/Summarize.py $w
~~~

[Build.ps1](Build.ps1) compiles the same DEM generator and lift analysis library used for EXAMM‑13. The published replay reused the existing DEM captures. A fresh run of the reference generator reproduced all eight seed and trajectory binaries byte for byte. Raw GPU readbacks and private relocated beds stay in scratch storage.
