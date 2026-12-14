# How the tensor Relay predicts motion

[Results](README.md) · [Network](Relay.cpp) · [Parameter order](Engine.py) · [First search](Fit.py) · [Second search](Refine.py) · [Test](Score.py)

This experiment asks how much the 300-step drift of [EXAMM - 11 Relay](../../14-EXAMM-11/Sand/Method.md) changes when a network exchanges **directional motion and persistent contact history** through shared carrier nodes. It has a strong material-point inductive bias. The public comparison concerns position prediction for simulated Sand. It cannot establish the right internal forces for dry litter.

## What was designed and what was learned

The earlier Relay used one recurrent scalar per point and two direct pair passes. The new graph connects each moving point to 9 nearby carrier nodes in 2D or 27 in 3D. Updating a carrier pools messages from many points, so the returning message can represent indirect contact. The recurrent state stays with the point as neighbours change. It does not track a hidden vector for each pair.

Each dimension has a separate genome with **27 real-valued coefficients and one two-bit connectivity mask**. The evolutionary search mutates drift, velocity retention, tensor recurrence, cross terms, compression and shear channels, carrier transfer, wall channels, the scalar neuron and all four of its outgoing gains. The first bit enables the slack input to the neuron. The second enables an interaction between directional norm and the compression gate. Dormant parameters remain in the file. This is a bounded evolutionary search over an explicit family. It does not run the full upstream EXAMM topology engine or a TRACE checkpoint.

There are strong hand-designed assumptions.

- The spatial graph uses quadratic B-splines, normalized pooling and local first moments, as in an affine material-point transfer. The fixed grid has 80 cells across the 0.8 m 2D domain and 36 across the 0.6 m 3D domain. The network updates 14 or 10 times per observation. These internal rounds are expensive. Neither count is inferred from the test cases.
- The tensor basis, signed compression and dilation channels, smooth competition, box-face directions and vertical axis encode prior knowledge. The fit begins near the [earlier Sand calibration](../../09-EXAMM-6/Data/Calibration/Material.md). Examples include the grid, wall slide initializers 0.2 and 0.5, shear and bulk initializers 1,088 and 816 in message coordinates and directional thresholds 1.25 and 1.63. These priors are specific to simulated Sand. The [EXAMM - 6 analytical solver](../../09-EXAMM-6/Continuum.cpp) remains a separate comparator. The new decoder has no deformation-gradient integrator or constitutive solver following its prediction.
- Initial displacement persistence, vertical drift, scalar bias and scalar self-connection come from the [2D](../../14-EXAMM-11/Sand/Results/fixed2.json) and [3D](../../14-EXAMM-11/Sand/Results/fixed3.json) version 11 files. That inheritance traces back to EXAMM - 10 Hybrid. Only these four values are inherited from the earlier recurrent graph. Their values can change in training.
- There is no position repair, velocity clamp, sleep rule, reference injection or separate gravity kick after decoding. Invalid coordinates and very large speeds fail the candidate. The score script requires finite rollouts and records actual excursions from the box.

## One internal update

The two seed positions determine initial velocity by their backward difference at 400 Hz. A half-interval adjustment uses the learned drift and the number of internal rounds. Hidden channels start at zero. In [Relay.cpp](Relay.cpp), coordinates are measured in cells, velocity in metres per second and `h` is the duration of one round divided by the cell spacing.

At a point let `A` be the returned first velocity moment, `S` the symmetric recurrent tensor, `u` velocity, `s` accumulated slack and `q` the scalar neuron. The tensor input combines lag, the symmetric moment, a rotation-sensitive interaction and a quadratic moment. The signed balance activates opposing compression and dilation channels. For readability the equations omit small denominator guards.

```text
R = A − Aᵀ
Z = lag S + gradient (A + Aᵀ) + spin (R S + S Rᵀ) + curve Aᵀ A
b = traceIn tr(Z) + retention s
c = ReLU(−b)
s′ = ReLU(b)
T = Z − tr(Z) I / D
r = ||T||F
q′ = tanh(bias + loop q + shearInput r/(r+.01)
          + compressionInput c/(c+.01) + optional voidInput s′/(s′+.02))
```

A smooth competitive activation `C(a,b) = a / (a⁴ + b⁴ + 10⁻³⁰)^(1/4)` mixes positive features. It also parameterizes sliding near a wall. The neuron changes how much directional memory is retained, how affine motion transfers and how the tensor drives outgoing messages.

```text
k = C(threshold (1 + gateOut q′) c, r)
optional k ← k (1 + extra r/(r+c+.01) (1−k))
l = −c + coupling (tr(Z)+c) c/(c+.01)
S′ = k T + l I/D
W = (affine − affineOut q′²) A/h
    − h [shear (1 + normalOut q′) S′ + bulk (1 + pressureOut q′) l I]
```

The point emits `u + W δ` at each connected carrier offset `δ`. The carrier applies learned persistence to the weighted average and adds a learned vertical bias. At wall carriers the positive incoming component drives a normal hinge with weight `normal`. Tangential velocity is multiplied by `1 − stick C(slide × incoming, tangential speed)`. Both are internal graph operations. They encode the directions in which a stationary box can react. No exact nonpenetration, Coulomb condition, energy conservation or stability guarantee follows.

The return uses the same spatial weights. Velocity becomes the local average and the first moment becomes `feedback h` times the weighted sum of carrier velocity outer products with offsets. Position advances by `h` times the returned velocity. Every point updates on every round.

## Search and controls

[Engine.py](Engine.py) checks the digest of every complete [indexed record](../../13-EXAMM-10/MPM/index.csv) before decoding. The [existing training prefixes](../../13-EXAMM-10/MPM/README.md) contain 51 and 19 whole scenes. Every fifth scene is reserved for model selection, giving 41 and 16 training scenes and 10 and 3 validation scenes. Every training scene appears in each search. Each window keeps all point IDs. As in the earlier protocol, only the first 302 recorded states per scene are decoded. A training epoch covers scenes, not every possible window. No new data was downloaded for this run.

The training prefixes are a small ordered subset of the public training objects. Some of the historical calibration work predates this validation split. For example, an earlier wall estimate used training record 5 in 2D. This record is in the current validation set. Treat those scores as **model-selection diagnostics**. The official test data stays separate. Prior public test results for other approaches motivated this experiment, so the comparison is exploratory.

For a window the loss combines mean and last pointwise position RMSE, mean and last backward-difference velocity RMSE, mean centroid displacement error and velocity RMSE over the first 20 and 80 predictions. Each scene has equal weight. The zero-error seed is excluded in training.

```text
L = P + .12 P_last + .025 V + .005 V_last + .15 centroid + .004 V20 + .01 V80
```

1. [Fit.py](Fit.py) evaluates seven candidates per generation. A generation uses seven 2D or two 3D scenes shared by all candidates. A shuffled first pass covers 180-step rollouts from the original seed. A second covers 160-step rollouts with shifted starts, including the final 160 steps. The last three generations use 300 steps. This gives 15 and 19 generations. A bounded Gaussian population inherits the best three genomes and mutates two links. Archive the elite and weighted parent at each phase end.
2. [Refine.py](Refine.py) runs another full pass over the training scenes. After inspecting first-stage validation behaviour, we widened the search for pressure coupling and directional thresholds. This pass uses a factorial start and eight candidates per generation, followed by local mutation. Its inherited candidates always come from the first training phase, independent of their validation ranks. The 2D horizon is 300. The 3D horizon is 210 for six generations and 300 for two. Four additional genomes join the first six.
3. Each candidate runs 300 steps on every validation scene. Mean validation loss across scenes decides the winner. All ten candidates and the validation controls are archived in [choose2.csv](Results/choose2.csv) and [choose3.csv](Results/choose3.csv). The filenames `fixed2.json` and `fixed3.json` refer to intermediate winners. **The final model files are [locked2.json](Results/locked2.json) and [locked3.json](Results/locked3.json).**
4. [Controls.py](Controls.py) checks the selected models against the calibrated starting point with the scalar output path disconnected, then removes selected paths without retraining. `no_loop` removes the scalar self-loop. `no_gain` disconnects its four outputs on the evolved model. `no_history` removes explicit lag, slack retention and the scalar loop but leaves the tensor cross term. `reset_state` removes the cross term as well. `reset_all` additionally removes the first moment. Position and velocity still advance in every case. This tests dependence on channels at inference. It does not measure what a separately trained architecture could recover.

Counting every evaluated candidate on every selected scene, the two searches contain 1,071 windows in 2D and 394 in 3D. Of those, **483 and 74** respectively use all 300 predictions from the original seed. These uninterrupted training windows cover all 41 training scenes in 2D and 8 of 16 in 3D. The shorter training windows cover the rest. All 10 validation candidates per dimension and all official long trajectories run the full 300 predictions. The 2D refinement winner uses the slack connection. The 3D first-search winner instead uses the norm interaction.

## Reproduction

Use Python 3 with NumPy and LLVM MinGW on Windows x64. From the repository root, prepare the [two training prefixes](../../13-EXAMM-10/MPM/README.md) and [two test objects with metadata](../../09-EXAMM-6/Paper/README.md). Only the raw files are needed. Use a fresh scratch directory for each run. No model training requires a GPU.

```powershell
$src = 'Approaches/15-EXAMM-12/Sand'
$work = 'Checks/Examm12/Sand'
$raw = 'Checks/Examm10/MPM'
$test = 'Checks/Examm6/paper-input'
New-Item -ItemType Directory -Force $work | Out-Null
clang++.exe -std=c++20 -O3 -march=native -shared -fno-math-errno -funroll-loops -ffp-contract=off -static "$src/Relay.cpp" -o "$work/Relay.dll"
python -B "$src/Fit.py" $work $raw
python -B "$src/Refine.py" $work $raw
python -B "$src/Score.py" $work $test
python -B "$src/Controls.py" $work $raw
python -B "$src/Compare.py"
python -B "$src/Probe.py" $work
python -B "$src/Audit.py" $work $test
python -B "$src/Provenance.py" $raw $test
```

For a **single-scene replay without retraining**, compile the DLL as above and run `python -B "$src/Replay.py" $work $test 2 1`. The final two arguments give dimension and one-based trajectory ID. [Replay.py](Replay.py) checks the archived source, selected parameters and official test object, then prints the new and archived errors and whether the DLL digest matches. It leaves the archived scores untouched.

The workers run at most eight independent CPU rollouts. The scorer writes to the local `Results` directory. Run in a fresh checkout to preserve an earlier archive. Training seeds and the bounds are explicit in the scripts. The executable digest, source files, training manifests, search logs, validation selections and official test object hashes are checked at different stages. A new compiler or CPU can change binary hashes and long closed-loop trajectories. Timing under concurrent CPU load cannot support a speedup claim against a GPU implementation.

### Independent checks

- [Audit.py](Audit.py) calls the same locked DLL from a second driver with no cached predictions. It replays all 130 long trajectories. This checks reproducibility and the metric code independently, using the same model implementation. Distances use float64 sums of squared vector components. Differencing the position error and dividing by 0.0025 s gives velocity error. This operation is algebraically equivalent to subtracting separately differenced velocities. The [audit log](Results/audit.csv) includes differences from the original float32 scores, counts of unique IDs crossing a boundary, numbers of outside observations, final counts and maximum single-axis excursions. These are point-centre tests at the 301 aligned outputs. Intermediate states inside an update are excluded.
- [Provenance.py](Provenance.py) hashes each complete payload and its first two translated float32 frames. It compares all indexed training and validation records with every official test record and checks [the archived sensitivity study](../../09-EXAMM-6/Results/material.csv). If the original small prefixes are present, it checks that their bytes match the start of the larger training files. [Record-level provenance](Results/provenance.csv) covers only exact matches in original point order. It cannot exclude geometric similarity, common simulation templates or broader research exposure.
- [Probe.py](Probe.py) replays 40 transitions from rest at the box centre, then compares a single point approaching the low x wall with its reflected high x counterpart. The reported acceleration is the constant discrete acceleration that gives the same total displacement from a zero initial backward difference. The [probes](Results/probe.csv) establish numerical checks on two simple inputs.
