# MPM training windows

The material-point examples come from the public [learning_to_simulate datasets](https://github.com/google-deepmind/deepmind-research/tree/master/learning_to_simulate). We read contiguous prefixes of the Sand and Sand-3D **training** objects. [Extract.py](Extract.py) pins both byte strings by SHA-256 and ignores the trailing incomplete record. The 400 Hz test files live in a different directory and are opened only by the [evaluation harness](../Paper/Run.py).

| Object | Bytes downloaded | Training cases | Validation cases | Windows per case |
| --- | ---: | ---: | ---: | ---: |
| Sand | 134,217,728 | 41 | 10 | 1,536 |
| Sand-3D | 805,306,368 | 16 | 3 | 4,096 |

[Inputs by scene](Inputs) · [Offsets and hashes](index.csv) · [C++ feature extraction](Window.cpp)

Every fifth complete record is reserved for validation before sampling. A fixed per-scene generator chooses distinct pairs of start time and point ID among the first 302 positions. We generate 128,512 training and 27,648 validation windows. Windows can overlap in time inside one split. The prefixes represent only part of the available data. Neither random sampling across the full files nor independence of overlapping windows is implied.

Each 32-step tensor uses the same 20 motion scalars, eight spatial vectors and next-displacement target as the DEM stream. The source stores positions without particle radii, contact forces or tool labels. We translate into box coordinates and encode each nominal radius as one, following the 0.0036 and 0.0068 radius conventions of the [TRACE paper](https://arxiv.org/html/2609.02991v2). The mass points are samples of a continuum material. They can occupy configurations that would be implausible for rigid discrete spheres. Treating a dataset coordinate unit as a metre for scaling is a modeling assumption. At the decoder the inverse scale is 1/3.6 in 2D, 1/6.8 in 3D and 1 in the litter box. A 2D sample has zero out-of-plane movement.

## Regenerate

From the project root with PowerShell, Python with NumPy and x64 LLVM-MinGW installed, use a fresh scratch directory. The raw records and tensors stay outside the repository.

~~~powershell
$src = 'Approaches/13-EXAMM-10/MPM'
$work = 'Checks/Examm10'
$base = 'https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets'
New-Item -ItemType Directory -Path "$work/MPM" -Force | Out-Null
curl.exe -fsSL --max-filesize 134217728 -r 0-134217727 "$base/Sand/train.tfrecord" -o "$work/MPM/Sand-train.tfrecord"
curl.exe -fsSL --max-filesize 805306368 -r 0-805306367 "$base/Sand-3D/train.tfrecord" -o "$work/MPM/Sand-3D-train.tfrecord"
clang++.exe -std=c++20 -O3 -static -shared '-Wl,--threads=1' "$src/Window.cpp" -o "$work/MPM/Window.dll"
python -B "$src/Extract.py" $work
~~~
