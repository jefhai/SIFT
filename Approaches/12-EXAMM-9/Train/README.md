# From independent simulations to a frozen neural solver

[DEM cases](../Data/README.md) · [EXACT search](../Evolution/README.md) · [Export parity](../Check/Parity.md) · [Full-bed methods](../Check/Methods.md)

## What was fitted

The [selected graph](../Evolution/winner.json) predicts eight auxiliary channels from 20 normalized scalars and three recurrent values per grain. EXACT evolved that topology on 32-step sequences. Search used a 144-window training subset and a 96-window validation subset. The extra decoder, activity prefilter, choice of observations and radial message architecture were designed separately. The search did not measure each candidate's GPU time or evolve the entire solver.

[Model.py](Model.py) preserves the exact recurrent edge mask. The trained decoder consumes 20 transformed inputs plus eight evolved outputs, then uses two SiLU layers of width 24 and 16. Eight bounded coefficients combine the [vector observations](../Features.h) into a proposed displacement in mm per 1/120 s. A ninth logit decides whether to move. The orientation channel allows a learned vertical response. The proposal can use the surrounding grains' previous motions and signed tool geometry. It has no dedicated angular momentum or persistent per-pair friction state.

[Graph.py](Graph.py) learns separate three-channel radial networks for grain pairs and surfaces. Each channel applies a learned positive gain to a ReLU of a learned centre minus normalized distance. The model sums outgoing directional messages at each receiver. Its learned density coefficient attenuates the vector sum as total message strength grows. A surface network then sees the resulting latent position. Each of three layers reconstructs neighbours from the previous latent positions. We tie all 13 exchange parameters across layers. These layers impose a strong geometric prior, including repulsive responses, radial symmetry and a residual connection. They cannot directly predict tangential traction from pair slip. Equal and opposite total impulses, energy conservation and exact containment are not guaranteed.

## Training sequence

1. [Fit.py](Fit.py) trains the core and decoder for 14 epochs. Each epoch traverses all **179,200** 32-step windows (5,734,400 grain steps) sampled from the 11,059,200 training transitions. It alternates these batches with replacement samples of eight-step windows from the six [EXAMM - 8 full-bed panel trajectories](../../11-EXAMM-8/Train/README.md). This carries over limitations of the Grain GPU teacher and its common bed. The cost combines step displacement error, integrated drift, a squared-speed proxy and an activity label above 0.035 mm. The best [warm start](../Results/regression.csv) uses validation slices only.
2. [Graph.py](Graph.py) learns the exchange weights on noisy, compressed DEM frames. Losses include recovery of the recorded positions, overlap penalties and synthetic one-dimensional targets for quiet contact and wall separation. These targets explicitly teach an idealized response. They are used during training only. [Pretraining trace](../Results/graph-pretrain.csv).
3. [Roll.py](Roll.py) jointly tunes both models using predicted positions and history. Three patches per update, 88 updates, horizons of 4, 8, 16, 32 and 64, with gradients truncated every four steps. Gradients flow through local distances but not edge selection. Hard activity is trained with a straight-through estimator. A small panel batch anchors each update. Twelve validation patches score 32 free steps every eight updates. Update 80 won. [Rollout trace](../Results/roll.csv).
4. [Contain.py](Contain.py) fine-tunes only the 13 exchange parameters for 280 updates. The loss penalizes inward surface errors, excess messages in quiet configurations, position error and overlap. A calibrated buffer of 0.4% of the radius enters the auxiliary clearance loss. The saved [edge weights](edge.json) produce responses through the learned channels. There is no contact projection after the last layer.
5. [Calibrate.py](Calibrate.py) measures decoder intercept sensitivity on validation windows. [Operating points](../Results/gate.csv) include cuts from 0 to 4. We kept the unshifted logit. The coarse [activity classifier](../Gate.hlsl) uses the five trained coefficients from [version 8](../../11-EXAMM-8/Gate/gate.json) with the archived 99.5% recall operating point. Every grain is indexed and evaluated by the prefilter. A negative prefilter clears its recurrent state. A negative decoder retains the new state. Both remain visible to neighbours, with zero displacement.

The [GPU deployment](../Contacts.hlsl) uses the closest surface for observations. For messages it separates the nearest tool surface, floor and rounded side, allowing both sides of a corner to contribute. Training used a nearest-surface approximation. Dense evaluation on the rectangular patches sums the four side contributions, floor and nearest panel, as appropriate for those bounds. A projected tool pose informs distances and directions. Gravity, collision impulses, friction corrections and ballistic updates are absent from runtime code. The DLL schedules two 120 Hz transitions per 60 Hz simulated frame. Shader state is three recurrent scalars in a four-float allocation per grain.

## Development choices

The following are **single exploratory runs on a reused stroke**, also used for model selection. See [all snapshots](../Results/selection.csv). The [rotated benchmark](../../../Documentation/Media/AllSolvers/README.md) measures the frozen choice again on this same path.

| Candidate | Mean ms | Severe pairs at sweep end | Severe pairs after tip | Tray violations after tip |
| --- | ---: | ---: | ---: | ---: |
| Joint, nearest surface | 19.43 | 7,473 | 0 | 31,578 |
| Refined exchanges, nearest surface | 17.43 | 7,189 | 0 | 335 |
| Separate corner edges and stricter prefilter, selected | 15.09 | 7,303 | 0 | 0 |
| Same with decoder cut raised to 1 | 10.19 | 9,722 | 222 | 0 |

The third change combines geometry and prefilter changes. We cannot attribute its time difference to either in isolation. The faster decoder setting lost too much contact recovery. The selected solver still has a severe compression problem while digging.

## Reproduce

Run from the repository root. For inference or testing the published weights, no training is needed. With Python 3, NumPy and CPU PyTorch available, regenerate the shaders and build with LLVM-MinGW.

~~~powershell
$src = 'Approaches/12-EXAMM-9'
$work = 'Checks/Examm9'
python -B "$src/Train/Export.py"
./Tools/Build-EXAMM9.ps1 -Compiler clang++.exe
~~~

For offline work, regenerate [the 1,000 cases](../Data/README.md) under Checks/Examm9/Data and the [native samples](../Evolution/README.md) under Checks/Examm9/Evolution/Samples. Recreate the [version 8 panel captures and windows](../../11-EXAMM-8/Train/README.md) in Checks/Examm8 through Samples.py. The original run used CPU PyTorch 2.15.0. Parallel summation and the original teacher's GPU floating-point order can affect retraining.

~~~powershell
python -B "$src/Train/Check.py" $work
python -B "$src/Train/Fit.py" $work
python -B "$src/Train/Graph.py" $work
python -B "$src/Train/Roll.py" $work
python -B "$src/Train/Contain.py" $work
python -B "$src/Train/Calibrate.py" $work
~~~

The selected files were joint.json and contain.json in the scratch folder. In a separate checkout copy them to Train/motion.json and Train/edge.json to evaluate a newly trained pair, then export and rebuild. Test.py loads the published JSON files in this folder and checks shader regeneration. It needs the independent DEM cases and test windows only.

~~~powershell
python -B "$src/Train/Test.py" $work
python -B "$src/Check/Heldout.py"
~~~

[Check.py](Check.py) compares the differentiable and native observation encoders at 231 validation window starts. Maximum absolute error across the 47 values was 0.0000124. [Software shader parity](../Check/Parity.md) tests recurrent inference and the scalar exchanges on fixed inputs. These checks cannot establish physical accuracy.
