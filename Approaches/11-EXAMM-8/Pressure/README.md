# Vertical compression and release

Three **training-only** captures add dense overlap examples to the displacement experiment. Each starts from the same 1,850,398-grain bed. Scale every centre's height about the floor by the remaining height fraction, keeping the centre at least one grain radius above the floor. Radii, horizontal positions and identities stay fixed at initialization. All grains start at zero velocity and remain awake throughout the simulation. The panel stays parked 750 mm above the floor.

[Fork.py](Fork.py) generates a scratch variant of the [teacher capture](../Teacher/Capture.cpp). It reuses the Grain kernels and mask logic, increases the sleep counter threshold beyond the experiment duration and changes the initial states. It advances four Grain ticks per recorded step. Each trajectory includes the initial state and 32 subsequent observations at 120 Hz. The three 68 mm square crops share their initial locations with training cases 001, 005 and 006 respectively. All grains continue to interact outside the recorded region.

| Training input | Vertical reduction | Crop grains | Steps over 0.04 mm | Initial p99 depth | Final p99 depth |
|---|---:|---:|---:|---:|---:|
| [101](Inputs/101-Compression12-train/input.json) | 12% | 49,825 | 11,216 | 259 µm | 166 µm |
| [102](Inputs/102-Compression24-train/input.json) | 24% | 50,002 | 19,223 | 506 µm | 289 µm |
| [103](Inputs/103-Compression35-train/input.json) | 35% | 49,840 | 24,851 | 723 µm | 403 µm |

[Samples.py](Samples.py) uses the shared [feature extractor](../Train/Window.cpp). Each NPZ has 7,200 sequences of eight steps with float32 `rows[7200,8,47]` and int32 `samples[7200,2]` recording start and local owner ID. Each owner appears once per crop. At starts 0, 1, 8 and 18 we select 3,000, 3,000, 600 and 600 sequences. One quarter in each group begins within 3 mm of the floor, measured from the bottom of the grain. Every owner must be valid over the full window, including the preceding frame when available. The exporter checks each history and target displacement against the recorded coordinates. [Window statistics and hashes](summary.csv)

[Check.cpp](Check.cpp) counts each overlapping pair once when either centre remains valid throughout the trajectory. [Depth percentiles](overlap.csv) use only positive overlaps. In case 103 the count above 50% of summed radii declined from 62 to 2 after four solver ticks and to zero at observation 4. One such pair remained at observation 32. More moderate overlaps persisted and the mean bed height decreased slightly. The reference is the archived Grain solver under an artificial compression. Physical accuracy and rollout stability require independent evaluation.

At the first observation the activity classifier receives zero travel for the owner, its neighbours and the tool. It therefore suppresses the motion head on the entirely stationary compressed state. These early examples can train an active head but cannot by themselves teach the classifier to detect stationary compression.

## Reproduce

From the Sift root use Windows, D3D11 hardware, LLVM-MinGW clang++ and Python with NumPy. Use an empty scratch directory. GPU scheduling can change contact ordering. Row hashes identify this capture.

```powershell
$base = 'Approaches/11-EXAMM-8'
$src = "$base/Pressure"
$out = 'Checks/Examm8/Pressure'
python -B "$src/Fork.py" $out
clang++.exe -std=c++20 -O3 -I "$base/Teacher" -municode -static "$out/Capture.cpp" -ld3d11 -ld3dcompiler_47 -o "$out/Capture.exe"
& "$out/Capture.exe" "$base/Teacher" 'Assets/StreamingAssets/Approaches/02-Grain/Bed.bin' "$out/Raw"
if ($LASTEXITCODE) { throw 'Capture failed' }
clang++.exe -std=c++20 -O3 -shared -static "$base/Train/Window.cpp" -o "$out/Window.dll"
python -B "$src/Samples.py" $out "$out/Window.dll"
clang++.exe -std=c++20 -O3 -static "$src/Check.cpp" -o "$out/Check.exe"
$folders = (Get-ChildItem "$out/Raw/*-train" -Directory | Sort-Object Name).FullName
& "$out/Check.exe" $folders
```
