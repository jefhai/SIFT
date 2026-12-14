# Reproduce the edge-cell experiment

Use Python 3.12 with NumPy, SciPy, CPU PyTorch, PyTorch Geometric and the dependencies of the [authors’ loader](../14-EXAMM-11/Authors/README.md). The CPU host also needs CMake, LLVM-MinGW and the [pinned EXACT source](../03-EXAMM/ContactLab/fitness/README.md) under `Research/exact`. Use a fresh scratch directory with a few hundred MB of free space, separate from the repository. These PowerShell examples start at the SIFT root.

## Prepare inputs

Use the authors’ original checkout with LF line endings. The [pins](../14-EXAMM-11/Authors/files.json) cover both checkpoints and six source files. The [data manifest](../17-EXAMM-14/Data/manifest.csv) identifies the exact train and validation inputs. Existing verified copies can be reused. Preparing and reading those files does not start EXAMM‑14.

~~~powershell
$work = 'D:/Sift15'
$ref = "$work/Reference"
$data = "$work/Data"
$code = (Resolve-Path 'Approaches/18-EXAMM-15').Path
$pairs = "$work/Pairs"
New-Item -ItemType Directory -Path $work
git clone --no-checkout https://github.com/Data-Driven-Computational-Geotechnics/TRACE.git $ref
git -C $ref -c core.autocrlf=false checkout --detach 7c2ec2618b63f226f17cca9eb27dcb16ec784d0a
python.exe -B Approaches/17-EXAMM-14/Data/Prepare.py $data
python.exe -B "$code/Sequences.py" $ref $data $pairs
~~~

Each numbered folder such as `fit-D2-004` contains a source record and a NumPy archive with the two particle IDs, birth frame, concatenated edge and context vectors, birth memory and 32 teacher outputs. The sample generator checks the geometric cutoff every frame. To change the sampling plan, use a new output folder. The training and validation splits use independent scene numbering.

## Replay published cells without training

~~~powershell
python.exe -B "$code/Check.py" $ref $data "$code/Results/Distilled"
python.exe -B "$code/Validate.py" $ref $pairs "$code/Results/Distilled" $data "$work/Replay"
~~~

Replace `Distilled` with `Motion` or `Full` and choose a different replay output directory for the two other cells. The [validation code](Validate.py) uses the same original graph threshold, identical sorted neighbour IDs, learned birth function and spatial attention. It runs the released predictor in evaluation mode, with the authors’ original projection and box treatment. [Check.py](Check.py) exercises the carry logic on new, reordered, removed, recurring and empty edge sets and verifies frozen parameters and graph parity.

## Repeat evolution and comparison

For a new checkout without the EXACT source, run `git clone https://github.com/travisdesell/exact.git Research/exact` followed by `git -C Research/exact checkout --detach 16c19994e5cab1869fd50ec7b2a78edc62af8b32`. Start the library build with `mingw32-make.exe` on the path.

~~~powershell
$libs = "$work/fitbuild"
& ./Approaches/03-EXAMM/ContactLab/fitness/Build.ps1 -Build $libs -LibrariesOnly
python.exe -B "$code/Search/Build.py" clang++.exe $libs "$work/Bin"
python.exe -B "$code/Search/Build.py" clang++.exe $libs "$work/WideBin" --rank 16
python.exe -B "$code/Evolve.py" $ref $pairs "$work/Bin/Host.exe" "$work/Run"
python.exe -B "$code/Evolve.py" $ref $pairs "$work/WideBin/Host.exe" "$work/Wide" --rank 16
python.exe -B "$code/Motion.py" $ref $data $pairs "$work/Run" "$work/Motion"
python.exe -B "$code/Diagnostic.py" $ref $pairs "$work/Run" "$work/Motion" "$work/diagnostic.json" --wide "$work/Wide"
python.exe -B "$code/Validate.py" $ref $pairs "$work/Run" $data "$work/Audit"
python.exe -B "$code/Validate.py" $ref $pairs "$work/Motion" $data "$work/Calibrated"
python.exe -B "$code/Validate.py" $ref $pairs "$work/Wide" $data "$work/Full"
python.exe -B "$code/Archive.py" $work "$work/Results"
~~~

Run `python.exe -B "$code/Module.py" "$work/Run/D2/Search/Run/winner.json"` for the native replay check. Repeat for D3 and the Wide search. The raw 8-step parity samples serve serialization checks only. Training uses 32 steps.

Evolution uses one host thread and seed 15002 or 15003. PyTorch runs on two CPU threads. Candidate identity, validation timings and precision can depend on the software and machine. The archived cells let readers test predictions independently of retraining. Raw trajectory data, cached latents, the TRACE code and full original checkpoints stay outside the results package. See the [original TRACE license](TRACE-LICENSE.txt).
