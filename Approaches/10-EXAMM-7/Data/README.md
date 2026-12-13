# Training inputs and contact aggregation

[Input hashes and splits](sources.csv) · [Feature replay](Replay.cpp) · [Fit program](Pool.py) · [Selected parameters and measurements](fit.json) · [C++ and HLSL export](../Context.h)

The grain labels use the original [132 numbered DEM simulations](../../08-EXAMM-5/Data/manifest.csv). Each source name refers to its existing simulation folder under 08-EXAMM-5/Data. The [evolution index](../Evolution/Winners/sequences.csv) identifies the particular episodes used in each search. The [external model](../External/README.md) uses [numbered moving surfaces](../../09-EXAMM-6/Data/manifest.csv) and three [seeded plane batches](../External/Inputs). No deployed contact model received Sand test trajectories or the SIFT scoop mesh as training inputs.

## Fit

Replay the selected recurrent pair model chronologically. Group both ends of each contact by simulation, frame and particle ID. Reconstruct the three-dimensional impulse from the reference directions and the two predicted magnitudes. For both prediction and target, add each impulse to one particle and subtract it from its partner.

A tanh unit weights each edge using normalized overlap, approach speed, slip and absolute vertical alignment. The selected slip weight is zero. A second unit uses the contact count and mean weight at each particle. Use the lower endpoint gain on a pair, cap the result at one and cap each endpoint gain at 2.45 divided by its degree. The uniform control keeps the degree limit. The solver adds a stricter bound for dense contacts after this fit.

Coordinate search minimizes the mean vector error in microNewton seconds divided by the square root of 0.06 plus the target magnitude, with a small squared weight penalty. Choose the best validation iteration across 28 sweeps. The first sweep won. The test split enters only after export. On 2,750 held-out particle frames the mean error moved from 1,492.66 to 1,487.67 nN·s. On the 1,284 frames with more than one neighbour it moved from 2,039.24 to 2,030.88 nN·s. These small reductions are conditional on recorded contact states.

## Reproduce

Run from the project root with NumPy, Python 3 and LLVM-MinGW. The last command rewrites Context.h, fit.json and sources.csv. The deployment build verifies the resulting hashes against [Models.json](../Models.json).

```powershell
New-Item -ItemType Directory -Force Checks
clang++.exe -O3 -std=c++20 -static '-Wl,--threads=1' ./Approaches/10-EXAMM-7/Data/Replay.cpp -o ./Checks/Replay7.exe
python -B ./Approaches/10-EXAMM-7/Data/Pool.py ./Checks/Replay7.exe
```
