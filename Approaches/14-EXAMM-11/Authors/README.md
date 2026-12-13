# TRACE with the authors’ weights

This comparison uses the authors' [TRACE source and checkpoints](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/tree/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a) and SIFT's [offline EXAMM - 11 Relay](../Sand/README.md). Both models start from the same two recorded positions, predict at 2.5 ms intervals and receive no future trajectory data. We kept each model's own learned response and boundary treatment.

**Direct replay covers all 30 2D trajectories and one 3D trajectory.** We chose 3D test scene 71 because it has the fewest particles (4,975). The full 3D comparison uses the authors’ published per-scene values. No release weights, external code or raw benchmark inputs are redistributed here.

![CPU replay comparison on the same initial conditions](Results/Checkpoint.png)

[Paired replay scores](Results/checkpoint.csv) · [Summary](Results/summary.csv) · [Error by step](Results/curves.csv) · [Replay consistency](Results/parity.csv)

## How to interpret the result

Across 30 direct 2D replays, the authors' model averaged **0.09303 m**, compared with **0.14770 m** for Relay. TRACE had less position error on 28 trajectories and less velocity error on 29. Omitting the initial zero-error position changes the two means to 0.09334 and 0.14819 m. Differences from the preprint can reflect conventions, rounding and numerical variation over 300 updates.

On the single 3D replay, Relay's mean position error was 0.09988 m and TRACE's was 0.11501 m. TRACE had the lower final position error (0.12359 versus 0.13350 m) and lower mean velocity error (0.611 versus 0.725 m/s). A result from the smallest case cannot establish a general advantage. The paper's rounded position result on that case was 0.1152 m.

The [full published comparison](Results/appendix.csv) pairs every public test ID by its original split index and checks the ordered particle counts. The table entries in [TRACE v2, Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2) were converted to metres. We excluded differences within half a printed rounding unit from counts of wins. No pair fell inside this interval. In 2D, Relay had lower mean position error in 2 of 30 cases and cleared the 30% reduction target on one. In 3D these counts were 26 and 3 out of 100. It missed the **mean** target in both dimensions.

![Matched long trajectory errors against every published scene](Results/Appendix.png)

## Which TRACE is being compared?

| Measurement | Model | Coverage |
| --- | --- | --- |
| Local checkpoint replay | Authors’ 128-channel model with 16 memory values per pair and eight message-passing blocks | 30 complete 2D rollouts and one complete 3D rollout, CPU |
| Published TRACE | Single-run appendix rows in the paper | All 130 published test rows |
| [SIFT compact TRACE](../../05-TRACE/README.md) | Four channels, four memory values and two rounds with separately trained weights | 1,850,398-grain litter bed with a moving scoop, GPU |

The local menu's TRACE scene is unchanged. The published checkpoints have no moving scoop input. Substituting a different tray, scale, slats, seven radii and a different population would change this experiment. The CPU replays ran concurrently and had different thread counts. We make no speed comparison from their wall times.

## What TRACE calculates outside the learned weights

- The [node decoder](https://arxiv.org/html/2609.02991v2#S2.SS5) predicts the external acceleration, which can represent gravity. The edge decoder predicts contact values. The architecture makes normal magnitudes nonnegative, limits tangential force using a friction bound and applies opposite contributions to the pair.
- The [released state update](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/trace/tracegnn/model3d.py#L704-L909) applies semi-implicit Euler, projects overlapping particles and constrains the floor and horizontal walls. The checkpoint uses the post-projection displacement as the next velocity. It leaves the top open. We used the released implementation intact for these operations, including the default 25 projection iterations.
- Relay uses learned vector messages with engineered directions, sign restrictions and activation functions. It considers all box faces and has no separate overlap projection. The [real-time EXAMM - 11 DLL](../README.md) is another model, with an explicit schedule and learned support and motion branches. Its timing cannot be paired with Relay's error.

## Reproduction details

[Run.py](Run.py) validates SHA-256 for the [source and checkpoints](files.json), loads weights with strict key checking and uses evaluation mode with gradients disabled. It follows the [reference loader](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/common/eval_any.py) and [frame convention](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/common/render.py#L43-L62). The seed displacement is frame 1 minus frame 0. The checkpoint uses one nominal tick internally. For the reported velocity metric, position differences are divided by 0.0025 seconds. The primary position average includes the shared, zero-error initial position. We also report a future-only mean over 300 predictions. Each trajectory carries equal weight.

The default replay uses the upstream graph search. The optional CPU acceleration replaces only candidate enumeration. A SciPy tree over-includes possible pairs by one micrometre, then sorts them in row-major order and re-evaluates the same strict float32 squared-distance test. It checks graph identity on each starting state at both contact and projection cutoffs. We also compare hashes of complete predicted position arrays over all 300 updates for 2D case 21 and the first two updates for 3D case 71. Those spot checks cannot establish identical floating-point behaviour on every system.

Use Python 3.12 with PyTorch, PyTorch Geometric, NumPy, SciPy, h5py and Pillow. Local evaluation used CPU PyTorch 2.15.0, PyG 2.7.0, SciPy 1.18.1 and NumPy 2.3.5. Use a fresh work directory and the [verified public test files](../../09-EXAMM-6/Paper/README.md). Preserve upstream file bytes when checking out the pinned revision. Save the [v2 paper HTML](https://arxiv.org/html/2609.02991v2) as `trace-v2.html` in the indicated directory for the appendix comparison.

~~~powershell
$src = 'Approaches/14-EXAMM-11/Authors'
$data = 'Checks/Examm6/paper-input'
$ref = 'Checks/Examm11/Reference'
$w = 'Checks/Examm11/Official'
git clone --no-checkout https://github.com/Data-Driven-Computational-Geotechnics/TRACE.git $ref
git -C $ref -c core.autocrlf=false checkout --detach 7c2ec2618b63f226f17cca9eb27dcb16ec784d0a
python -B "$src/Run.py" $ref $data "$w/Original2" 2 21 20 28 --threads 2
python -B "$src/Run.py" $ref $data "$w/Full2-0" 2 29 2 16 11 17 22 19 --threads 2 --tree
python -B "$src/Run.py" $ref $data "$w/Full2-1" 2 8 1 13 27 18 30 7 --threads 2 --tree
python -B "$src/Run.py" $ref $data "$w/Full2-2" 2 6 15 23 4 3 14 5 --threads 2 --tree
python -B "$src/Run.py" $ref $data "$w/Full2-3" 2 9 26 12 10 24 25 21 --threads 2 --tree
python -B "$src/Run.py" $ref $data "$w/Accelerated3" 3 71 --threads 5 --tree
python -B "$src/Run.py" $ref $data "$w/Exact3" 3 71 --threads 2 --steps 2
python -B "$src/Run.py" $ref $data "$w/Tree3" 3 71 --threads 2 --steps 2 --tree
python -B "$src/Compare.py" $w 'Checks/Examm6/trace-v2.html'
python -B "$src/Chart.py"
~~~

[Compare.py](Compare.py) refuses mismatched checkpoint and data hashes or incomplete predictions. [Chart.py](Chart.py) draws from the archived tables and can run without PyTorch. As the preprint is revised, the original HTML hash can change. The extracted values are archived in the matched appendix table.
