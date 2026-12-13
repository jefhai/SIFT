# EXAMM - 9 · Dense motion topology search

[Input index](Index.csv) · [Sample counts and hashes](Corpus.json) · [Native search](Search.cpp) · [Candidate archive](Winners) · [Selected graph](winner.json) · [Validation](Validation.csv)

## Selected topology

The eight searches trained **7,200 proposals** with **5,855 distinct active graph signatures**. Of these signatures, 2,345 met all deployment constraints. Seed 9457, candidate 603, won on the size-penalized validation score. It has 262 active parameters, three hidden nodes and five delayed links reading three saved activations. The persistent sources are transformed input 15, hidden node 21 and output-layer node 27. Both 21 and 27 have self-loops.

The selected validation subset scored 0.024504 MSE, rising to 0.074360 when the previous activations were reset every step. Independent NumPy replay of the eight-step binary parity sample differed by at most 2.98e−8. The PyTorch export differed by at most 9.24e−7. Replaying the entire 32-step selection subset in PyTorch gave 0.02450434 MSE.

| Initialization | Full validation MSE | Final eight steps | Activity error |
|---|---:|---:|---:|
| EXAMM - 8 | 0.043637 | 0.034084 | 8.63% |
| EXAMM - 8 with history reset | 0.045826 | 0.036807 | 8.73% |
| EXAMM - 9 | 0.026423 | 0.020074 | 6.60% |
| EXAMM - 9 with history reset | 0.072336 | 0.074319 | 28.28% |

After selection, [the replay](Verify.py) compared frozen initializations on all 22,400 validation windows. All 100 cases favored EXAMM - 9 with intact history over both the prior model and the same weights with reset history. Auxiliary MSE fell 39.45% against EXAMM - 8 and 63.47% against the reset control. Restricting this check to the 17 validation cases entirely unused for topology ranking gave reductions of 37.34% and 63.04%. [Paired intervals](Validation-paired.csv) use 10,000 case-level bootstrap resamples, seed 9007. These estimates are conditional on the frozen models. Data, horizon and optimization budget all changed between the two searches.

The graph predicts seven directional motion labels and one activity label. These targets initialize the network before [motion fine-tuning](../Train/Fit.py). The validation errors here are dimensionless. They measure prediction from recorded observations. They cannot establish closed-loop stability, runtime speed or physical accuracy at full scale.

## Training records

Every raw [simulation](../Data/manifest.csv) supplies 97 ordered states for 144 grain IDs, yielding 96 consecutive one-step displacements. [Samples.py](Samples.py) splits each grain trajectory into three disjoint blocks of 32 target intervals. One randomly selected block per grain ensures full identity coverage. Each case contributes another 80 blocks sampled without replacement. The fixed random seed is 14927 plus the simulation index.

The second pass selects up to 16 blocks in each of five strata, in order. A near-tool window includes a moving nearest surface within 0.25 mm of a grain. A fast window reaches 0.7 mm of travel in one step. The impact proxy combines at least 0.2 mm of travel with high local occupancy. The dense stratum uses the occupancy criterion alone, a weighted volume feature above 0.6. Quiet windows never exceed 0.04 mm per step. Unused places are drawn uniformly from the remaining blocks. The near-tool and impact labels are proxies. Neither requires a resolved contact impulse.

| Split | Cases | Windows | Grain steps | Near tool | Dense | Quiet | Fast |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train | 800 | 179,200 | 5,734,400 | 47,240 | 80,997 | 53,270 | 72,808 |
| Validation | 100 | 22,400 | 716,800 | 6,010 | 10,456 | 6,432 | 9,284 |
| Test | 100 | 22,400 | 716,800 | 5,991 | 10,373 | 6,898 | 9,183 |

Event counts overlap. Split assignments follow simulation IDs. Evolution, selection and the auxiliary comparison use only training and validation. Test records are prepared and checked for integrity for the separate tuned evaluation.

The three tensors are raw little-endian float32 in C order, shape `[windows,32,47]`. Columns 0–19 hold the EXAMM - 8 observation map. Columns 20–43 hold eight 3D basis vectors, ordered as in [Features.h](../../11-EXAMM-8/Features.h). Columns 44–46 hold the next displacement in millimetres, prior to any normalization. We check target and preceding displacement against the raw coordinates at every row. Files named `*-windows.csv` record the source folder, start, grain and selection stratum of every window. [Index.csv](Index.csv) gives a zero-based offset in windows within each split and the hashes of each source and output slice.

[Window.cpp](Window.cpp) preserves the EXAMM - 8 spatial query and uses that same encoder. The dense container also has side walls at ±half_x and ±half_z. Their distances and normals enter the nearest-surface query before encoding. [Compatibility.py](Compatibility.py) compared this extractor with four consecutive eight-step calls to the previous implementation for every grain in the first ten training scenes. With identical boundaries all 138,240 rows matched bit for bit. Enabling the extra walls changed the surface channels of 22,805 rows. All other channels remained identical. See [Compatibility.json](Compatibility.json).

## Search method

[Train.py](Train.py) launches eight seeded CPU searches, up to four concurrent, using [EXACT](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) and the [existing Windows build](../../03-EXAMM/ContactLab/fitness/Build.ps1). Each single-worker process uses two islands of six, 900 proposals, the three-mutation setting, five stochastic backpropagation iterations, one-step recurrent edges and simple tanh nodes. Each starts with freshly initialized dense input-to-output edges and one additional mutable self-recurrent hidden route. The previous checkpoint supplies no starting weights.

Topology selection uses 144 training windows from 143 cases and 96 validation windows from 83 cases. Random indices within evenly spaced portions of each split cover all ten families. These subsets include 35 and 23 near-tool windows, respectively. [Winners/sources.json](Winners/sources.json) stores the exact selected indices and hashes. Downstream motion fitting has access to the larger tensors. All 32 consecutive observations participate in each candidate's training and scoring. Hidden state starts at zero once per sequence.

The eight targets follow [EXAMM - 8](../../11-EXAMM-8/Train/Samples.py). Divide each basis vector by its length floored at 0.2. Project the next displacement onto that vector, multiply by 0.65 and apply tanh. Replace the eighth projection with +0.8 above 0.04 mm displacement or −0.8 otherwise. Full sequence MSE averages the squared error over all steps and all eight channels. Late MSE uses the final eight steps. Bias MSE squares each window's time-mean signed residual in each of the first seven channels before averaging. Activity error counts the fraction of incorrect eighth-channel signs.

```text
response = MSE + 0.30 late_MSE + 0.15 bias_MSE + 0.025 activity_error
score    = response × (1 + 0.012 lag_values + 0.004 hidden_nodes + 0.00005 parameters)
           + 0.000001 lag_values
```

The score determines EXAMM insertion and final ranking. Deployment permits one to four lag values, one to three hidden nodes and at most three direct edges on a path. A delayed edge must complete a feedback cycle. Ineligible models receive a penalty above 1,000. Cost terms approximate storage and arithmetic. No GPU timing entered this search.

Every candidate is replayed independently against EXACT's validation MSE. The graph fingerprint hashes enabled reachable edge endpoints and lag depths after sorting. It ignores weights, innovation numbers and edge list order. Hidden node order remains significant. Fingerprints distinguish practical wiring changes, with no guarantee of uniqueness up to graph isomorphism.

## Export and checks

The JSON format matches [EXAMM - 8](../../11-EXAMM-8/Evolution/README.md). Edge endpoints index the topologically ordered node array. The node ID is an innovation number. All activations apply tanh, including input and output nodes. Lag zero uses the current step. Lag one uses state saved after the previous step. The `state` list orders persistent activations.

The parity file is little-endian float32 `[16,8,28]`, preserving compatibility with the existing PyTorch check. It contains the first eight steps of the first 16 selected validation windows, with the 20 inputs followed by the eight binary-checkpoint predictions for each step. In the JSON, `steps` describes this parity sample and `fitness_steps` describes the search horizon.

## Reproduction

Run from the Sift root with Python 3.12, NumPy 2.3.5, LLVM-MinGW clang++, CMake, mingw32-make and the pinned EXACT checkout in Research/exact. The first command verifies the saved search without training data. For a fresh search, generate the raw cases using the data instructions, then choose fresh output directories. The sample files and raw cases are regenerated locally.

```powershell
$dir = 'Approaches/12-EXAMM-9/Evolution'
$run = 'Checks/Examm9/Evolution'
$data = 'Checks/Examm9/Data'
python -B "$dir/Verify.py"
& "$dir/Build.ps1" -Compiler clang++.exe -Out $run
python -B "$dir/Samples.py" --data $data --out "$run/Samples" --dll "$run/Window.dll"
python -B "$dir/Catalog.py" --samples "$run/Samples" --out $run
python -B "$dir/Train.py" "$run/Node.exe" "$run/Samples" "$run/Search" --budget 900 --iterations 5 --train 144 --valid 96 --workers 4
python -B "$dir/Verify.py" --root "$run/Search/Winners" --samples "$run/Samples" --out "$run/Validation.csv"
clang++.exe -std=gnu++20 -O3 -static -shared '-Wl,--threads=1' Approaches/11-EXAMM-8/Train/Window.cpp -o "$run/Reference.dll"
python -B "$dir/Compatibility.py" --data $data --reference "$run/Reference.dll" --current "$run/Window.dll" --out "$run/Compatibility.json"
```
