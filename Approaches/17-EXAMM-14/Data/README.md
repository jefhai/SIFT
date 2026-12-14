# Sand inputs for EXAMM-14

[Preparation script](Prepare.py) · [Numbered scene manifest](manifest.csv) · [Archived test digests](../../16-EXAMM-13/Table5/inputs.csv)

These are fixed prefixes of the public GNS Sand splits. The four source files below contain simulated material-point trajectories. The loader stops at a predetermined scene count for each split. It keeps the first 302 position frames per scene, preserving the exact binary32 coordinates and particle order.

| Dataset | Source | Scene IDs | Particles per scene | Total particles |
|---|---|---|---:|---:|
| 2D | [Training](https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets/Sand/train.tfrecord) | `train/D2-1` to `train/D2-48` | 107–1,812 | 47,413 |
| 2D | [Validation](https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets/Sand/valid.tfrecord) | `valid/D2-1` to `valid/D2-12` | 273–1,929 | 15,830 |
| 3D | [Training](https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets/Sand-3D/train.tfrecord) | `train/D3-1` to `train/D3-20` | 5,444–16,091 | 190,974 |
| 3D | [Validation](https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets/Sand-3D/valid.tfrecord) | `valid/D3-1` to `valid/D3-6` | 7,244–15,601 | 65,363 |

Each ordinal starts at 1 within its source object. The split, dimension and ordinal together identify a scene. Prefix sampling is deterministic but may underrepresent some initial conditions. In particular, the smallest 3D validation scene has 7,244 particles. These subsets provide a pilot training budget. Reserve the separate [Table 5 test inputs](../../16-EXAMM-13/Table5/README.md) for evaluation after selection.

## Reproduction

Run from this folder with Python 3.10 or newer and NumPy. Use an output directory outside the repository. The staged files occupy 1,544,211,936 bytes plus the manifest. The loader streams complete TFRecords from GCS over HTTPS and skips downloading the rest of each object. The four prefixes contain 1,245,231,911 bytes of source records.

~~~powershell
python.exe -B Prepare.py D:/Sand14
python.exe -B Prepare.py D:/Sand14 --verify
~~~

The first command creates `train`, `valid` and a verified copy of the scene manifest. The second checks the staged data offline. No test binary is needed. The source checkout must include the [Table 5 input converter](../../16-EXAMM-13/Table5/Inputs.py) and its [TFRecord decoder](../../09-EXAMM-6/Paper/records.py).

## Binary format and checks

Every `.bin` starts with four little-endian unsigned 32-bit fields for dimension, scene ordinal, particle count and frame count. A little-endian float32 array shaped `[302, particles, 4]` follows. Y is vertical. Unused components are zero. At the recorded interval of 0.0025 seconds, two observed frames leave 300 future positions to predict. See the original [2D metadata](https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets/Sand/metadata.json) and [3D metadata](https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets/Sand-3D/metadata.json).

The manifest records each public source URL, GCS generation, byte offset, record length and three SHA-256 digests. The record digest covers the full original TFRecord including header and trailing checksum. The position digest excludes the 16-byte local header. The file digest includes it. The loader validates type 6, frame count and lengths, finite retained coordinates, and zero padding.

The offline check verified 86 distinct retained trajectories. It compared them with the digests of all 130 archived test inputs, substituting each candidate test ordinal in the header so different numbering cannot hide identical arrays. No exact duplicates were found. This check does not detect approximate duplicates, particle permutations or related initial conditions.
