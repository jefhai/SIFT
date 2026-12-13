# Training the shared motion network

[Dataset and split](../Teacher/README.md) · [EXAMM search](../Evolution/README.md) · [Early classifier](../Gate/README.md) · [Pressure study](../Pressure/README.md) · [Model comparison](../README.md)

## Data and supervision

The offline [Grain teacher](../Teacher/Capture.cpp) simulates the entire packed tray. Its numerical assumptions, friction, approximate contacts and sleeping behaviour influence the labels. These are synthetic examples, without measured litter trajectories. Each of the [ten indexed cases](../Teacher/Inputs) stores metadata, poses and validation evidence. The large position arrays can be regenerated locally. Six trajectories train the model, two select validation scores and two test new panel motions and geometry. None uses the player scoop. All share one initial bed.

[Samples.py](Samples.py) staggers eight-step windows and stratifies by maximum travel to include both motion and rest. It rejects incomplete neighbourhoods using the recorded 4 mm validity mask. The 66,513 training and 21,916 validation windows retain fixed centre IDs. [Window.cpp](Window.cpp) builds the spatial index and reuses the shader observation map. Each float32 row has 20 scalars, eight 3D vectors and a target 3D displacement. Units are mm per 1/120 s. The current and previous positions, radii and prescribed next tool pose are available inputs. Future particle positions only supply supervision. The coarse activity neighbourhood can exceed the 4 mm validity margin, so some neighbours outside a recorded crop can be missing from that classifier's inputs.

The [search](../Evolution/README.md) scores compact recurrent graphs using directional projections of motion and a binary movement target. The best graph initializes [Model.py](Model.py). We jointly fine-tune its active edges and the dense head on CPU in PyTorch. The search penalizes network size. GPU hardware timings are collected separately, outside evolutionary fitness.

## Controls

- **Fit** trains for 40 epochs on recorded sequences. Loss combines per-step vector error, a scaled square error, accumulated eight-step error, a squared-speed proxy and movement classification. Squared speed omits particle mass and is only an energy proxy. Each step receives observed positions and previous displacement. Only recurrent activations are rolled forward.
- **Recover** resumes Fit for 20 epochs with equal numbers of clean windows and windows perturbed by [Recover.py](Recover.py). Where neighbourhood density suffices, it offsets the current centre by 0.06–0.39 mm in a random direction. Past motion is held fixed and the next recorded position stays the target.
- **Constraints** resumes Fit for 18 epochs. About a quarter of training windows receive those perturbations. [Future.cpp](Future.cpp) records up to 12 nearby peer positions at the next step. Loss penalizes overlap exceeding the teacher's depth against these future peers. A local surface-plane penalty discourages displacement through the wall. These labels never enter a shader. Epoch 18 had the best validation score in this fit.
- **Packed** repeats Constraints with 21,600 [additional windows](../Pressure/Inputs) from the extra compressed-bed simulations. These examples train displacement and classification. The future-neighbour penalty applies to the original panel windows only.

Within each fit the validation score adds mean vector error, 0.25 times RMS error, 0.03 times integrated error and 0.4 times error at rest. The outer choice used the [full-bed development stroke](../README.md#how-the-model-was-selected). The [test](../Check/Heldout.py) removes centre IDs present in any of the training crops, including the pressure trials. Neighbour identities can overlap. Its 21,946 retained test windows use the same motion-stratified sampling and are not representative of every grain at rest.

## Reproduction

From the Sift root use x64 LLVM-MinGW, Python 3, NumPy and CPU PyTorch. Follow [Teacher](../Teacher/README.md) with `$data = 'Checks/Examm8/Teacher'`. Use a fresh scratch directory. A rerun of GPU data generation may vary due to atomics. Sample files are cached by folder name. Rebuild them in a fresh workspace for new captures.

```powershell
$src = 'Approaches/11-EXAMM-8'
$work = 'Checks/Examm8'
clang++.exe -std=c++17 -O3 -static -shared "$src/Train/Window.cpp" -o "$work/Window.dll"
python -B "$src/Train/Samples.py" $work
python -B "$src/Evolution/Verify.py"
python -B "$src/Train/Fit.py" $work
python -B "$src/Train/Recover.py" $work
clang++.exe -std=c++17 -O3 -static -shared "$src/Train/Future.cpp" -o "$work/Future.dll"
python -B "$src/Train/Constraints.py" $work
python -B "$src/Train/Fit.py" $work constraints
```

The base command uses the archived EXAMM genome. For a new topology search see [Evolution](../Evolution/README.md). To repeat the controls run `Fit.py` with `recover`, then follow [Pressure](../Pressure/README.md) and use `packed`. Build the [Gate extractor](../Gate/README.md) to evaluate both stages.

```powershell
python -B "$src/Check/Heldout.py" $work Constraints Fit Recover Packed
python -B "$src/Train/Emit.py"
```

[Emit.py](Emit.py) uses [the frozen weights](motion.json) by default. To export a newly trained candidate, supply the path to its motion.json, rebuild the DLL payload and rerun the tests in a separate checkout. To reconstruct the shipped motion checkpoint for [WARP verification](../Check/Parity.md) without repeating training, run `python -B "$src/Train/Restore.py" "$src/Train/motion.json" "$work/Restored/best.pt"` and point the parity test to that checkpoint. The reconstruction preserves the model numerically. Serialized checkpoint bytes may differ.
