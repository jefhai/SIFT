# Sand transfer method

This CPU experiment isolates one evolved recurrent path from the [EXAMM - 10 Hybrid](../../13-EXAMM-10/Train/Hybrid/motion.json) network and learns a small replacement motion decoder for each Sand dimension. The real-time litter model is developed separately. The experiment tests whether long closed-loop training and an always-evaluated message network reduce rollout drift. The earlier [post-hoc diagnosis](../../13-EXAMM-10/Paper/Diagnostics/README.md) motivated the design, so this is an exploratory comparison on an established public benchmark.

## What comes from EXAMM

[Fit.py](Fit.py) extracts twenty input biases, the twenty input connections to node 21, its bias and its self-loop. These 42 frozen numbers define one recurrent unit per material point. The two coefficients of the learned free-motion branch also come from Hybrid. They were originally estimated by regression on coherent motion. The remaining EXAMM graph, Hybrid motion classifier, activity prefilter and radial layers are omitted. There is no fresh topology search here.

[Relay.cpp](Relay.cpp) uses the same 20-dimensional graph observations and coordinate scaling as the previous CPU backend. Each unit updates as

```text
z[t,j] = tanh(inputBias[j] + observation[t,j])
h[t]   = tanh(bias + lag × h[t−1] + sum_j w[j] × z[t,j])
```

The two recorded positions initialize displacement. Hidden state begins at zero. All points update at every step. The inherited displacement-persistence and vertical-bias gains predict a first displacement vector. The encoded unit is 3.6 mm in 2D or 6.8 mm in 3D. The vertical bias is converted to those units. No sleep transition, analytic gravity correction, prescribed impact response, projection back into the box or velocity clamp runs after prediction.

## What is fitted here

Twelve scalar gains per dimension specify the two-pass decoder. They are learned by minimizing rollout error. Its vector basis includes displacement differences, the direction joining two points, and box-face normals. The learned responses are restricted by this basis. The parameter search also imposes explicit bounds and nonnegative gains for most channels. These assumptions are inductive biases. The fit cannot identify a unique constitutive law.

1. Build an unordered list from current positions within 3.6 encoded units. The inherited observation map uses its own shorter cutoff. Both decoder passes reuse this candidate list and recompute messages using the latest proposed positions.
2. For each candidate, let `n` point from the second latent point to the first and `v` be second minus first proposed displacement. Two learned radial activations are `a = ReLU(near − distance)` and `b = ReLU(reach − distance)`. Only edges with positive `b` contribute. The learned vector combines `pressure × a × n`, `diffuse × b × v` and `align × b × dot(v,n) × n`. A pair contributes opposite messages to its two endpoints. Each endpoint scales its sum by `(1 + history × h) / (1 + band × sum(b))`. Different gains can break pairwise cancellation.
3. For each inward wall normal, a learned hinge acts on the latent centre distance to that face. The response combines a normal channel `radial × z` and a tangential channel `−drag × gate × z / (1 + gate × z)` times the current tangential proposal, with `z = ReLU(wall − distance)`. Faces are visited in axis order. Wall positions and directions are geometry inputs. The decoder does not force a particular final surface distance.
4. Add the final displacement to position. Multiply the displacement by the learned `amount` for the next observation. Recurrent state and all predicted positions feed the next step. No reference state is inserted into a running trajectory.

The two passes share the same gains. Each [weight file](Results/fixed2.json) holds 56 float32 values in the order declared by `Params`. Slots 24–35 are the new decoder. Slot 3 is the inherited self-loop and slot 35 is its path’s contribution to the message gain. [Ablate.py](Ablate.py) zeroes each separately for a descriptive validation check after selection.

## Training and validation

Only the previously [indexed training-file slices](../../13-EXAMM-10/MPM/index.csv) supply training and validation trajectories. Each raw record is hashed before decoding. The training side contains 41 complete 2D scenes and 16 complete 3D scenes. Every fifth record is held out, yielding 10 and 3 validation scenes. Neither validation set contributes a decoder update. All scenes are simulated at their full particle count.

A bounded Gaussian population search uses random seed 410289 plus dimension. In 2D it evaluates 10 candidates per generation for 12 generations on five training scenes drawn without replacement within each generation. In 3D it uses eight candidates for ten generations on two scenes per generation. All candidates in a generation see the same trajectories. The current mean and previous winner are retained. The next search distribution uses the three lowest-loss candidates. The initial distribution, bounds, elite weights and update schedule are explicit in [Fit.py](Fit.py).

The first half of training uses 160 consecutive predictions and the second half 240. For each scene the objective sums mean position RMSE, 0.16 times final position RMSE, 0.03 times mean velocity RMSE, 0.006 times final velocity RMSE and 0.4 times mean centroid error. Positions are measured in metres and velocities in m/s. The weights express a modelling preference. Velocity uses backward differences over 0.0025 s. Fitness excludes the unchanged seed. Numerical divergence receives a large loss.

The initial candidate plus the midpoint and final population means and winners run for 300 predictions on every held validation trajectory. The lowest mean validation loss wins in each dimension. The [2D](Results/valid2.csv) and [3D](Results/valid3.csv) validation logs include all five candidates. [Score.py](Score.py) checks the validation winners, search logs, inherited parameters, compiled DLL and source digests before running the selected models on any public test record. Baseline velocity recovery is independent and has no input into this procedure.

## Reproduction

Use Windows x64, LLVM MinGW, Python and NumPy. From the project root, the training prefixes belong in `Checks/Examm10/MPM`. The test inputs follow the [existing public scorer](../../09-EXAMM-6/Paper/README.md). The [Hybrid replay](../../13-EXAMM-10/Paper/Run.py) must already have created a matching `Frozen.exe`, provenance and full trajectory CSVs. Use a fresh work directory for each rebuild. Each command uses at most two CPU workers.

```powershell
$src = 'Approaches/14-EXAMM-11/Sand'
$work = 'Checks/Examm11/Sand'
$raw = 'Checks/Examm10/MPM'
$test = 'Checks/Examm6/paper-input'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -march=native -shared -ffp-contract=off -static "$src/Relay.cpp" -o "$work/Relay.dll"
python -B "$src/Fit.py" $work $raw
python -B "$src/Score.py" $work $test
python -B "$src/Ablate.py" $work $raw
python -B "$src/Baseline.py" Checks/Examm10/Paper/Hybrid $test $work
python -B "$src/Compare.py" $work
```

A rebuild can change DLL hashes and long nonlinear rollouts. To replay the exact numeric weights on a new build, the source and coefficients should be verified separately from toolchain-specific binary identity. Raw trajectories and compiled libraries remain in scratch storage.
