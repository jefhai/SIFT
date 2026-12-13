# EXAMM - 10 · Matched searches at 400 Hz

[DEM selection](DEM/sources.json) · [MPM selection](MPM/sources.json) · [Hybrid selection](Hybrid/sources.json) · [Frozen validation replay](Validation.csv) · [DEM input index](Index.csv)

## Experiment

Each arm starts from the same mutable, densely connected 20-input, eight-output tanh graph with one self-recurrent hidden route. [Train.py](Train.py) runs the pinned [EXACT implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) via the [Windows build](../../03-EXAMM/ContactLab/fitness/Build.ps1). All three arms use seeds 10007, 10103, 10211, 10321 and 10427, two islands of six, three mutations, four stochastic backpropagation iterations and 400 proposals per seed. Each process runs on one CPU worker. Weights are initialized afresh. Each proposal undergoes supervised fitting, independent replay and a fitness-based selection decision inside EXAMM.

Each seed within an arm shares 108 training and 84 validation windows, each 32 steps. Every third window is deliberately drawn from sequences with receiver events. Other draws are uniform without replacement from the remainder. DEM and MPM each use only their own source for training and validation. Hybrid interleaves the first half of each corresponding sample list. The windows and their precise order, hashes and event counts are archived in each arm’s `sources.json`. All data sources for selection are separate from the test split. The downstream [decoder fit](../Train/Fit.py) uses larger datasets.

## Frozen initializations

| Arm | Graph signatures | Eligible signatures | Seed and candidate | Parameters | State words | Receiver steps in fitness | Selection score |
|---|---:|---:|---|---:|---:|---:|---:|
| [DEM](DEM/winner.json) | 1,605 | 480 | 10211 / 357 | 252 | 2 | 38 | 0.093067 |
| [MPM](MPM/winner.json) | 1,725 | 574 | 10103 / 399 | 270 | 4 | 40 | 0.131114 |
| [Hybrid](Hybrid/winner.json) | 1,631 | 515 | 10211 / 388 | 250 | 4 | 33 | 0.113250 |

The three arms evaluated 6,000 proposals in total. The fitness subsets differ by arm. Their scores select within each arm. Hybrid fitness included 16 DEM and 17 MPM receiver events. All 15 seed winners passed parity within 2.98 × 10⁻⁸. Frozen models were then replayed on both complete validation sets, without changing selection.

| Validation source | Initialization | MSE | MSE with history reset | Receiver miss rate | Inactive false positives |
|---|---|---:|---:|---:|---:|
| DEM | DEM | 0.06122 | 0.06548 | 6.69% | 60.90% |
| DEM | MPM | 0.07222 | 0.08222 | 38.27% | 22.38% |
| DEM | Hybrid | 0.05965 | 0.06252 | 0.00% | 99.52% |
| MPM | DEM | 0.14855 | 0.15611 | 9.01% | 91.89% |
| MPM | MPM | 0.04184 | 0.05206 | 82.12% | 2.14% |
| MPM | Hybrid | 0.06435 | 0.06722 | 5.81% | 96.53% |

History reduced aggregate auxiliary MSE in each replay. Receiver detection exposes a substantial trade-off. The hybrid classifier marks nearly all quiet observations as moving. The MPM classifier misses 565 of 688 MPM receiver events. A useful future control would balance false positives against misses explicitly on matched, stationary negative examples. These dimensionless auxiliary errors measure the search initializations on recorded observations. The trained decoder, closed-loop motion, and runtime speed require separate checks.

## Motion labels and transmission

The encoder uses the [EXAMM - 8 observation map](../../11-EXAMM-8/Features.h). Rows hold 20 scalar descriptors, eight 3D basis vectors, and next-step displacement. Distances are in mm, with MPM already transformed into the common reference scale by [its extractor](../MPM/Extract.py). Raw arrays are little-endian float32 in C order with shape `[windows,32,47]`. The evolution stage uses these reference units throughout. The MPM conversion sidecars are available to the decoder.

For basis vectors 0 through 6, each target is `tanh((0.65 × 400 / 120) × dot(next, basis) / max(0.06, |basis|))`. Target 7 is +0.8 when displacement exceeds 0.012 mm per interval, otherwise −0.8. The gate threshold and projection scales change with the 400 Hz cadence. The 20 scalar inputs remain unchanged. A receiver event requires all of the following.

- The grain previously travelled at most 0.012 mm and now moves more than 0.012 mm.
- Nearby grains have positive aggregate weight. Their weighted travel vector exceeds 0.012 mm and has cosine similarity above 0.5 with the grain’s next displacement.
- Observed movement of the nearest encoded surface is at most 0.00001 mm.

This label uses the next observation for supervision only. It describes aligned changes in motion. Shared acceleration or an unobserved moving boundary could also cause a positive label. The matched definition applies to both materials. The separate pulse trials in the DEM data include paired stationary controls and path labels, which support a distinct audit of causal attribution.

The [motion fit](../Train/Fit.py) deliberately broadens the range of receiver speeds and angles. It gives four times the direct displacement-error weight when previous receiver travel is below 0.025 mm, neighbour travel exceeds 0.025 mm, the next displacement exceeds 0.012 mm, the neighbour and next vectors have positive dot product and the wall-travel feature is zero. That criterion accepts wider angles while requiring stronger neighbour movement. The two masks need separate counts.

In the full validation tensors the search and fit criteria tag 3,185 and 12,176 DEM steps, with 1,548 in common. In MPM they tag 688 and 3,305 steps, with 19 in common. In the 30 DEM pulse validation scenes, 624 of 945 search events coincide with a recorded indirect path. Of these, 374 have over 0.04 mm of displacement change against the stationary control. The pulse windows contain 108,550 path-tagged steps overall, including contacts that persist well past onset. This proxy cannot recover every relayed step. The independent labels are audited by [Catalog.py](Catalog.py) outside the evolutionary score.

## Selection score

[Search.cpp](Search.cpp) resets recurrent history at the beginning of each window. The native optimizer uses conventional channel MSE to checkpoint a proposal. Before EXAMM inserts the genome, the driver independently replays this checkpoint, checks agreement with EXACT and adds the following terms to its selection score.

```text
response = MSE + 0.30 × late + 0.15 × bias + 0.025 × gate
               + 0.25 × receiver + 0.01 × missed
score = response × (1 + 0.012 × words + 0.004 × hidden + 0.00005 × parameters)
        + 0.000001 × words
```

Late MSE covers the last eight intervals. Bias averages squared temporal mean errors over the seven directional channels. Gate error is the fraction of all rows with the wrong activity sign. On receiver rows the weighted MSE triples the neighbour projection weight and doubles the gate weight, dividing by 11. Missed is the fraction of these rows with nonpositive gate output. This explicitly weights indirect motion in evolutionary selection for all arms. Eligibility requires all inputs, true feedback, one to four saved scalars, one to three hidden units, and feedforward depth at most three. Ineligible candidates incur at least 1,000 extra points. State and operation counts are proxies for device cost. This search contains no GPU timing.

Each seed archives the native genome, exported active graph, parity fixture and score ledger. Graph signatures hash sorted reachable endpoints and lag values, ignoring weights and disabled genes. Hidden node ordering matters. The parity fixture stores 16 validation windows × eight steps × 28 float32 values, with the exported 20 inputs followed by eight native predictions. [Verify.py](Verify.py) replays the export in NumPy and audits score arithmetic. Supplying the original tensors additionally checks the selected rows, masks and receiver terms.

## DEM extraction

[Window.cpp](Window.cpp) computes features at the current grain positions using the prescribed end-of-step tool pose, static tray walls and previous neighbour displacements. [Samples.py](Samples.py) verifies both the past and target displacement against raw coordinates. Each of the 1,000 [DEM simulations](../Data/manifest.csv) has 144 particles and 97 observations. Split each trajectory into three disjoint 32-interval windows and randomly keep one per grain. Draw 80 additional windows without replacement, taking up to 16 per stratum in priority order of receiver, near tool, fast, dense impact, dense and quiet. Any leftover places are filled uniformly. A near tool has gap below 0.25 mm and encoded travel above 0.002 mm. Fast windows reach at least 0.21 mm per step. Dense windows have weighted volume feature above 0.6. Dense impacts also reach 0.06 mm per step. Quiet windows stay at or below 0.012 mm per step. The fixed per-case seed is 14927 plus its simulation index.

[Corpus.json](Corpus.json) summarizes 179,200 training windows, 22,400 validation windows and 22,400 test windows. The generated `*-windows.csv` files contain individual starts and particle IDs. [Index.csv](Index.csv) stores source and tensor hashes with offsets per simulation. Counts of overlapping events are descriptive. Adjacent windows from the same simulation are correlated.

## Reproduction

Run from the Sift root with Python, NumPy, LLVM-MinGW clang++, CMake, mingw32-make and the pinned EXACT source. Start with the archived audit. For a new run, regenerate the DEM and MPM inputs and choose a fresh output path.

```powershell
$e = 'Approaches/13-EXAMM-10/Evolution'
$data = 'Checks/Examm10/Data'
$mpm = 'Checks/Examm10/MPM'
$out = 'Checks/Examm10/Reproduction'
$dem = "$out/Samples"
python -B "$e/Verify.py"
& "$e/Build.ps1" -Compiler clang++.exe -Out "$out/Bin"
python -B "$e/Samples.py" --data $data --out $dem --dll "$out/Bin/Window.dll"
python -B "$e/Catalog.py" --data $data --samples $dem --out $out
foreach ($arm in 'DEM','MPM','Hybrid') {
    python -B "$e/Train.py" "$out/Bin/Node.exe" $dem $mpm $arm "$out/Search-$arm"
    if ($LASTEXITCODE) { throw "Search failed for $arm" }
    Copy-Item -LiteralPath "$out/Search-$arm/Winners" -Destination "$out/$arm" -Recurse
}
python -B "$e/Verify.py" --root $out --dem $dem --mpm $mpm --out "$out/Validation.csv"
```
