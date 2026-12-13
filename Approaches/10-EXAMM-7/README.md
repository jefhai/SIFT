# 10 · EXAMM - 7

[Results and limitations](Results/README.md) · [GPU scoop trials](Results/GPU/Report.html) · [Sand comparison](Results/Sand/Report.html) · [Training data](Data/README.md)

Open **Play/Sift.exe** and press **0**. Press **Tab** to change the slat count, scoop substeps or neighbour attention. Turning attention off gives every contact equal weight before the safety limits. The other learned models remain active. Use **R** to reset or **Esc** to switch scenes. EXAMM7.dll owns its D3D11 buffers and physics. Unity sends a tool pose and renders the result.

## What changed

EXAMM - 6 learned the moving surface response. This scene also predicts the interaction of each active grain pair and how the surrounding grains modify that interaction. Neighbours share one evolved set of weights. Each contact has its own state. The simulator reevaluates the model from current inputs at each active step.

| Calculation | How the model was trained | What the program still supplies |
|---|---|---|
| [Pair impulses](Evolution/README.md) | Three EXAMM searches on integrated DEM impulses. The selected 52-parameter network emits normal and opposing-slip magnitudes per reduced mass. | Candidate detection, relative velocity including spin, directions, conversion to per-body velocity and torque. |
| [Neighbour weighting](Data/README.md) | Fit eight coefficients to the net 3D impulse at each grain. | Current graph construction, symmetric endpoint combination and stability limits. |
| [Tray and scoop response](External/README.md) | A shared network with two history inputs and hidden widths 16 and 8 predicts both impulse magnitudes from generic plate and wall simulations. | Exact solid primitives, feature IDs, separation, normal calculation, local wall velocity and support tests. |
| Friction | Fit grain friction on sliding contacts and a surface envelope on moving plates. | Nominal material descriptors, the friction cone and the sign of slip. |
| [Gravity and flight](External/README.md) | Estimate three constant acceleration biases and two displacement coefficients from contact-free observations. | Time intervals, coordinate frames and a conservative endpoint for contact detection. The fitted displacement applies to free grains. |
| [Mass and spin](Data/Material.md) | Fit the radius exponent, mass coefficient and rotational response from 900 training grains. | The assumed homogeneous material, radius and lever arm. |

Only the pair network was evolved with EXAMM. The surface network uses supervised training. The other learned relationships are small regressions or fitted constants. They recover the synthetic teacher's material and gravity. They cannot infer an unknown material or a new gravity field from a single snapshot.

## Inside a step

1. [EXAMM7.cpp](EXAMM7.cpp) advances eight nominal 1/480 s intervals per 60 Hz simulation frame. The moving tool can split a local interval in two or four. [Predict and LocalPredict](Contacts.hlsl) prepare positions, velocities and the spatial index. Sleepers keep their individual states. The full pass indexes all 1,850,398 grains.
2. [Surface.hlsl](Surface.hlsl) projects a contacting grain out of the solid, derives local features and evaluates the wall response. Prior feature identity controls memory reuse. Fixed tray sides and floor have separate histories. Primitive identifiers never enter the network.
3. A separate Gather dispatch pools current contacts before Solve evaluates the shared pair network. The recurrent value is packed at half precision with a stable neighbour ID and prior normal. Separation and wake clear stale associations. Pairs crossing the local substep boundary restart memory on synchronization. The [storage layout](Storage.h) reserves four inline contacts and up to 896 additional four-record pages per stripe per bank. The history allocation is about 1 GB.
4. Solve updates translation and spin. It constrains positive work and limits the total influence of simultaneous contacts. A separate position correction reduces overlap. Loaded grains use static support checks, friction-dependent damping and sleep thresholds. A grain free of contacts and support uses the fitted displacement.

This is a hybrid solver. Geometry, explicit position projection, static sticking, speed and work limits, contact scheduling and sleeping still affect motion. For example, the wall impulse is bounded between the closing speed and twice that speed when the grain moves into a wall. A position correction can change potential energy. The model does not guarantee energy conservation or eliminate interpenetration.

## Reproduce

Use Windows x64 with LLVM-MinGW, Node.js and D3D11. Run the following from the Sift root. The first command verifies the [frozen inference files](Models.json), builds the DLL and five compute kernels and runs the software tests. The second uses the packaged assets and requires a fresh destination.

```powershell
./Tools/Build-EXAMM7.ps1 -Compiler clang++.exe -Check
./Approaches/10-EXAMM-7/Check/Run.ps1 -Compiler clang++.exe -Assets Play/Sift_Data/StreamingAssets/Approaches -Results Checks/Scene10 -Screen -Probes
```

[Windows build](../../Documentation/Development.md) · [GPU protocol](Check/README.md) · [CPU and shader agreement](Parity/README.md) · [Sand tests](Paper/README.md) · [EXAMM training](Evolution/README.md) · [Plate and flight training](External/README.md)

The [TRACE paper](https://arxiv.org/html/2609.02991v2) motivates the contact graph and individual recurrent histories. The [archived scene](../05-TRACE/README.md) uses a compact local model. The Sand comparison uses the published aggregate errors as the reference. Neither comparison establishes a speedup over the authors’ full network.
