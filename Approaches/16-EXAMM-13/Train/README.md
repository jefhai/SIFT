# Training and selecting the transport network

[Trainer](Rollout.py) · [Validation trace](fit.csv) · [Motion weights](motion.json) · [Transport weights](transport.json) · [GPU inference](../Contacts.hlsl)

[Training duration study](Duration/README.md) compares the packaged 144-update fit with a 432-update extension on the same validation groups. The extension remains separate from the player.

## Separating the experiments

1. [Planning checks](../PLAN.md) identified a double subtraction of wall travel in the old training penalty, a mismatch between training and deployment limits, and missing grain sizes. [Matched refits](Core.md) isolate these effects. The 0.01781 mm approach result belongs to an intermediate proposal experiment.
2. [EXACT search](../Evolution/README.md) evaluated 576 proposals under three seeds. There were 479 distinct active graphs and 181 distinct eligible graphs. Seed 13007, proposal 167, produced the selected four-state search result. In the matched refit at width 1.57, its mean error was 0.05236 mm versus 0.04852 mm for the refitted two-state EXAMM‑12 topology. The search used structural costs. GPU times were measured separately outside evolution.
3. The final fit starts from the [previous EXAMM network](../../15-EXAMM-12/Train/motion.json). It retains the two recurrent states, inherited trained pair and surface weights, airborne model and contact-history routes. The shared motion network and its context-dependent output activation receive new weights. We selected the **Middle** run after [full-bed development trials](../Bench/Study.md). Pooled produced smaller stop fractions but greater overlap at +400 ms. The new four-state search winner remains available for research.

## What is learned

Each supported grain supplies the shared model with 20 scalar features and eight vector directions. The recurrent graph and decoder predict motion **v** and whether to move. The former fixed output scale was 0.466627 mm per 2.5 ms. With **m** the local mean displacement and **w** the surface displacement, the selected activation uses millimetres per step.

~~~text
s² = 0.4666268² + 1.1975256 ‖m‖² + 1.0737734 ‖w‖²
output = v / (1 + (‖v‖² / s²)²)^(1/4)
~~~

The two positive gains were optimized from the data. The activation can admit larger motion in moving neighbourhoods. Its direction comes from the network. The model uses the same weights across grains, surfaces and slat counts. No velocity override, stop clamp or analytical contact impulse was added. Native code still provides geometry and neighbourhood queries, scheduling, hard routing, learned message evaluations, state updates and integration. The DEM reference resolves spin. The packaged model has no separate learned angular state for each grain.

The [384-case corpus](../Data/README.md) splits by seed group. Only the 256 training cases update weights. The training approximation repeatedly feeds predicted positions and motion back to the model. It includes two contact exchanges per step, the endpoint surface penalty, a hard movement decision with a straight-through gradient and receiver gating. It omits the complete GPU work schedule, unsupported release and pulse routes. The supported path is a proxy for the full DLL.

The six weighted loss terms are mean mass-weighted trajectory distance, displacement error, excess pair compression, excess surface intrusion, a squared-speed discrepancy and motion of reference grains near rest. Their weights are 1, 0.55, 5, 3, 0.36 and 0.75. The squared-speed term is an energy proxy. AdamW uses learning rates 0.000012 for motion and 0.020 for the activation. Each of 144 updates uses three patches, initially for 8 steps and later 32, with a 128-step rollout every 48th update. Gradients stop at eight-step boundaries. Every 24 updates, four fixed batches of four 12-step windows from the validation split select a checkpoint. Update 144 had the lowest validation loss.

## Frozen supported-route test

[Per-case measurements](../Results/HeldOut.csv) · [By seed group](../Results/Groups.csv) · [Aggregation](../Bench/Score.py) · [Shader agreement](../Test/Proposal.md)

After choosing the deployment model, each of 64 held-out scenes supplied one 64-step sequence spanning 80 ms either side of the stop. The model starts with the recorded position and last displacement and zero recurrent state. It then runs without resetting. The control loads version 12 with its fixed output range in the same two-exchange proxy. This is a network comparison, separate from the full DLL comparison with compact TRACE.

The mean of per-case 3D position RMSEs fell from **6.223 to 5.261 mm**. All 16 held-out seed groups improved on average. The relative reduction was 15.47% with a descriptive 95% percentile interval of 12.93–17.94% from 10,000 resamples of the 16 groups, keeping all four branches together. This interval describes variation in these generated groups. The [full solver](../Reference/README.md) had higher position error on the equal-load fixture.

## Refit or score

From the EXAMM‑13 scene folder, generate the data first, then use Python 3, NumPy and CPU PyTorch. Paths below use a scratch directory beside the SIFT project. The first command fits to scratch. The second uses the checked-in parameters and writes scores without training.

~~~powershell
$w = '../../../Checks/Examm13'
$base = '../15-EXAMM-12/Train/motion.json'
python -B Train/Rollout.py "$w/Data" $base "$w/Middle" 13001 144 middle
python -B Train/Rollout.py "$w/Data" $base "$w/Scores" 13001 144 middle --evaluate
~~~

Compare the five emitted JSON and HLSL files with this folder before rebuilding. [Motion.hlsl](Motion.hlsl), [Bed.hlsl](Bed.hlsl) and [Edge.hlsl](Edge.hlsl) compile into the packaged shader. The software D3D11 check evaluates the exported motion proposal on recorded inputs.
