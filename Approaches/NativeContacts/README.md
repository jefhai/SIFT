# Native EXAMM contact models for SIFT

Local research build, 16 December 2026. The C++ EXAMM engine from the EXACT project performed evolution, selection, recurrent backpropagation and weight updates on the CPU. Both contact networks started with new genomes. Neither prior contact weights nor PyTorch participated in training. Python and NumPy prepare the physical observations, launch the native processes, replay exported graphs and write shader code. The runtime uses the GPU for inference and the surrounding simulation. No GPU code is called by [Train.ps1](Train.ps1).

**Known regression.** EXAMM‑17 passed 21 of 22 [development checks](../20-EXAMM-17/Train/Native/Results/stability.txt). The 99th percentile of grain top heights three seconds after bare-floor discharge was 6.836 mm versus 5.452 mm in the DEM reference. The 25.37% error exceeds the existing 20% limit. A repeat gave 6.806 mm (24.83%). The former cell on the same browser and current host produced 6.077 mm (11.47%). The original archived measurement used earlier host files. This build is experimental. The DEM and contact targets are synthetic and use assumed properties. These results establish neither measured material accuracy nor superiority to TRACE.

## Contact audits

Lower RMSE is better. Each comparison uses the same synthetic histories as the corresponding archived baseline. Those histories have been evaluated before. They are excluded from fitting and selection, but no longer constitute a blind external test. The reported gains include changes to the data and training objectives.

| EXAMM‑16, 550 histories | [Former](../19-EXAMM-16/Results/audit.csv) | [Native](../19-EXAMM-16/Train/Native/audit.json) | Reduction |
|---|---:|---:|---:|
| Tangential velocity, mm/s | 11.4851 | 7.9496 | 30.8% |
| Spin surface velocity, mm/s | 13.8841 | 12.4249 | 10.5% |
| Tangential position, mm | 0.5230 | 0.3833 | 26.7% |
| End position, mm | 1.0613 | 0.7285 | 31.4% |

The 550 histories use 11 withheld materials and 50 driving conditions. The separate 330-history development split gave 0.3997 mm versus 0.5640 mm. Clearing recurrent feedback every step increased that split's position error to 1.1834 mm. The [friction cell](../19-EXAMM-16/Train/Native/winner.json) retains four values and uses 16 hidden nodes with 257 active parameters. The EXAMM‑13 motion networks remain frozen. Collision geometry, choice of a primary contact, gain application and integration remain in SIFT.

| EXAMM‑17, 2,000 histories, dimensionless | [Former](../20-EXAMM-17/Results/audit.json) | [Native](../20-EXAMM-17/Train/Native/audit.json) | Reduction |
|---|---:|---:|---:|
| Sliding | 0.23079 | 0.21592 | 6.4% |
| Rolling | 0.05163 | 0.04856 | 5.9% |
| Rebound | 0.03118 | 0.01533 | 50.8% |
| Normal recovery | 0.01104 | 0.00299 | 72.9% |

The [EXAMM‑17 cell](../20-EXAMM-17/Train/Native/winner.json) has 18 hidden nodes, 346 active parameters and one recurrent value per retained contact. Clearing feedback raised sliding error to 0.50524. The response targets include prescribed restitution and a compliance formula. Their RMSE measures the ability to reproduce those target functions. Neighbour search, contact matching, impulse projection, the impact gate and integration remain in the solver.

## Method

1. [Prepare](prepare.py) 4,620 training and 540 validation histories for EXAMM‑16, each 48 steps at 400 Hz. The tangential DEM fixtures include matched material changes. EXAMM‑17 starts with 9,600 randomized histories, 4,641 dense contact windows from four 48 kHz simulations and 1,600 validation histories. Each contains 16 observations at 1,200 Hz. A reduced-mass contact teacher produces the four labels from loads and kinematics.
2. Build a private copy of EXACT at `16c19994e5cab1869fd50ec7b2a78edc62af8b32`. The existing [build adapter](../03-EXAMM/ContactLab/fitness/Build.ps1) adds deterministic seed inputs and separate selection fitness. [build.py](build.py) adds the [task losses](Loss.inc) and [rollout derivatives](rollout.py). It corrects disabled genes skipping their gradient slots in the isolated build. The upstream checkout stays clean. Each refinement checks native gradients against central differences on one validation sequence before fitting.
3. [Search.cpp](Search.cpp) calls native EXAMM genome generation, stochastic backpropagation with its Adam optimizer, and insertion. Run four 256-candidate searches for each version, two islands of six genomes per search, initial widths 8, 12, 10 and 14. Each search uses 256 shuffled training and 192 validation histories with three fitting iterations per candidate. Mutations operate on simple tanh nodes with one-step delays. The fitness uses validation error with a size and state cost. This is a restricted EXAMM search. The executable records all 1,024 proposals per model, including candidates outside the deployment limits.
4. Refit the four winning graphs per version on complete training splits, first for 3 + 3 + 2 iterations, then 4 + 4 + 4. EXAMM‑16 feeds back predicted slip and rotation in the last three passes. [Validation](compile_cell.py) ranks 24 checkpoints per model. It combines velocity, spin, position and end-position error for 16 and weighted response MSE for 17. Selection preserves recurrent state. No prior contact model supplies labels or parameters.
5. The first EXAMM‑17 winner missed the bare-floor height limit at 23.65%. This prompted a [second study](impact.py) with 6,200 synthetic oblique-impact and deceleration histories plus 1,100 new validation histories. Each of the four native finalists received three additional four-iteration fits. Only CPU validation on the combined histories selected the checkpoint. The unchanged discharge test is now a development check. Its error increased despite lower contact RMSE. The [first cell](../20-EXAMM-17/Train/Native/Initial) and [first checks](../20-EXAMM-17/Train/Native/Results/Initial/stability.txt) are retained.
6. Export the native binary, active graph, reference predictions and shaders. Native double-precision CPU replay differed by at most 3.6 × 10⁻¹⁵. Across 16 full sequences per model, maximum absolute output difference was 1.02 × 10⁻⁶ or less in D3D11 and 2.77 × 10⁻⁵ or less in [WebGPU](../20-EXAMM-17/Train/Native/Results/web-parity.json). The limit is 10⁻⁴. These checks evaluate the cells independently of whole-scene stability.

## Reproduction

From the SIFT root on Windows use a clean pinned checkout at `Research/exact`, LLVM-MinGW clang++, CMake, Python and NumPy. This study used Python 3.12.14 and NumPy 2.3.5. To replay the packaged CPU audits and check the saved physical results, run these commands. The second exits with status 1 for the known discharge failure.

~~~powershell
python -B Approaches/NativeContacts/verify.py
python -B Approaches/20-EXAMM-17/check.py
python -B Approaches/20-EXAMM-17/check.py --historical
~~~

Use a fresh run directory for training. The optional -Bulk argument accepts the original 4,641-window NumPy archive. Without it the launcher regenerates the dense DEM cases. The training command leaves active weights untouched.

~~~powershell
$run = Join-Path $env:TEMP 'SIFT-native-study'
./Approaches/NativeContacts/Train.ps1 -Run $run
~~~

To replace local contact exports after inspecting the validation rankings, run the following in order. The scripts write both Train/Native directories, leaving the historical weights in Train intact. For a paired web checkout, set SIFT_WEB to its public directory. Rebuild the Unity player with Assemble.Build for Windows.

~~~powershell
python -B Approaches/NativeContacts/freeze.py $run
python -B Approaches/NativeContacts/freeze_impact.py $run
python -B Approaches/NativeContacts/verify.py
python -B Tools/WebGPU/auger.py
python -B Tools/WebGPU/auger17.py
./Tools/Build-EXAMM16.ps1
~~~

For post-training inference checks, use D3D11 and a hardware WebGPU browser with Node, Edge and Playwright. These commands refresh the current physical score files. Archive previous runs first. The bare-floor replay and the [former-cell replay](../20-EXAMM-17/Train/Native/Results/Legacy/gpu.csv) use 5,043 incoming grains. The [repeat](../20-EXAMM-17/Train/Native/Results/Repeat/gpu.csv) measures variation on the same host. The prepared cone contains 7,557 grains. Basin runs use 120,000 and 300,000 grains.

~~~powershell
python -B Approaches/NativeContacts/parity.py $run clang++.exe
node Tools/WebGPU/native-parity.cjs $run
node Tools/WebGPU/impacts17.cjs
node Tools/WebGPU/bed17.cjs
node Tools/WebGPU/bench17.cjs
python -B Approaches/20-EXAMM-17/check.py
~~~

