# Training and measuring load-bearing contacts

[Results](README.md) · [Search driver](Search.cpp) · [Load integrator](Loads.h) · [Test harness](Audit.cpp)

## Physical model

The [EXAMM paper](https://www.se.rit.edu/~travis/papers/2019_gecco_examm.pdf) motivates searching architectures with mixed recurrent cells. [TRACE](https://arxiv.org/html/2609.02991v2) motivates keeping history local to each contact. The [LAMMPS granular model documentation](https://docs.lammps.org/pair_granular.html) and its [tangential history description](https://docs.lammps.org/granular_tangential_models.html) provide background for the analytical spring, damping, memory and friction cap. The specific network, loading schedule, coefficients and thresholds here are project choices. See the [prior literature review](../fitness/Literature.md) for scope and open questions. No novelty claim follows from these tests.

The [project size distribution](../../../../Documentation/Measurements.md) gives seven representative diameters from 1.09 to 3.06 mm. With solid density 1,600 kg/m³ a sphere of radius r has mass m = 4πρr³/3. A bed 50 mm deep at the assumed bulk density of 960 kg/m³ would produce a nominal overburden pressure of 470.72 Pa at the base if the entire weight were distributed uniformly. Our isolated pair test uses

```text
pressure = 960 × 9.80665 × depth_m
applied axial load = m_top × 9.80665 + pressure × π r_top²
equilibrium compression = applied load / normal stiffness
```

The projected area is an approximation. A grain in a bed can transmit load along several contacts, and walls can carry weight. The [column](Columns.md) instead sums actual simulated weights, and the [moving bed](Bed.md) has no prescribed interior pressure. A fixed base in the column retains the pair's material reduced mass for damping. The pocket and squeeze fixtures use the limiting case of infinite support mass.

## Training and validation

The original [36 training and 8 validation histories](../reference/README.md) are supplemented by [16 training and 4 validation histories](Preload.md) with quiet compression, changing loads, or small shear. Each contains 64 samples. The model inputs preserve the original eleven scaled features. Applied gravity, depth, target force and future state are excluded. Both arms get material stiffness as an input.

**Direct** fits the two reference forces in units of 0.032 N. **Slope** replaces the first training target in memory with (kₙ − 205)/180, so the network learns to reproduce the given normal stiffness. This simplifying choice is a strong physical prior and a deliberately easy supervision target. The CSVs always store forces. For normal compression δ, positive approach speed v, reduced mass m* and damping ratio ζ, decode the first tanh output y as

```text
k = 205 + 180 y                               N/m
Fn = max(0, k δ + 2 ζ sqrt(k m*) v)          N
```

This bounds stiffness to 25–385 N/m. A positive instantaneous stiffness alone does not guarantee passivity when k changes over time. The learned second output is shear in units of 0.032 N. The dynamics clamp applied shear to ±µFn. The direct arm also clamps negative predicted normal forces to zero for dynamics. Raw prescribed errors are measured before that final projection. Selection uses decoded force error for both arms. The internal validation MSE used for choosing each genome's weights differs in units between the arms.

Three paired seeds run with four workers, three islands of eight, 20 stochastic backpropagation iterations per genome and one-step recurrent delays. The [settings](results/settings.json) contain exact flags. The runs use the same [derived EXACT build](../fitness/Methods.md) as the previous experiment. The optimizer minimizes supervised sequence loss. **Before population insertion**, every trained candidate also runs eight axial simulations, twelve [free impacts](../fitness/Physics.md) and the GPU timing and parity test.

### Selection loss

```text
J = 1000 F + 2.5 E + 2 P + 2 S + 2 G + 0.04 min(40, U) + 4 R
```

- F is the mean sum of squared decoded force errors over 768 validation samples, in network force units.
- E, P and S use the existing [energy, peak overlap and separation metrics](../fitness/Impacts.h). G is the fraction of validation impacts with excess final kinetic energy above a relative tolerance of 10⁻⁶.
- U is the median GPU time in µs per step over 131,072 resident slots. Validation histories 5 through 12 provide eight repeated 64-step traces. Three timed sequences follow warm-up. A maximum CPU/GPU discrepancy at or above 0.001 in normalized force units gives the candidate a loss of one million plus its training-stage validation MSE. Six candidates triggered the penalty.
- R averages the load loss across eight validation cases. Each starts just touching at rest. Under equal and opposite loads the signed overlap follows m* δ″ = load − Fn. The semi-implicit Euler update runs 8,000 steps of 2 µs and resets history on separation. The final 2,000 steps measure RMS compression error e relative to equilibrium δ₀, RMS relative speed u scaled by δ₀√(kₙ/m*) and the open fraction q.

A case settles if q = 0, e ≤ 0.10 and u ≤ 0.05. Each completed case contributes min(3,e) + min(2,2u) + q, plus 0.30 for any reopening and 0.30 for missing the settling criteria. Invalid states or exceeding the smaller grain radius in absolute displacement or 100 times the reference speed incur 8. The weights and thresholds are design choices. The validation seed is 713183 plus case index. The 56 test loads use 328677 plus index, seven diameter classes at each of 0, 1, 3, 7, 14, 26, 38 and 50 mm. The 48 original cases retain the old seed 579211. The full tests never enter ranking.

## Shear memory intervention

[Stick.h](Stick.h) and [Stick.hlsl](Stick.hlsl) reuse the frozen slope models. This additional test asks whether a physical shear state can stop the residual motion of a learned contact. It changes inference and costs one extra float per contact. The search did not include this extra computation in its cost term. We measure its full cost after selection.

1. Integrate signed tangential slip speed vₜ into displacement ξ while loaded. Clear ξ if normal support vanishes. Reset the whole pair state when a contact ends.
2. Compute elastic shear −kₜξ and the nominal damping force d = −2ζₜ√(kₜm*)vₜ. Project the network's shear prediction minus elastic shear onto [d − |d|/2, d + |d|/2]. This contribution opposes slip and vanishes at rest. The spring can still support a nonzero force.
3. Add elastic shear, clamp to ±µFn and correct ξ on sliding so the spring and damping reproduce the clipped force. This scalar history is appropriate for the planar tests. A moving 3D bed needs a transported tangential vector.

The [constant control](Audit.cpp) uses 205 N/m with analytical shear. The other control uses the analytical reference throughout. The three previous physics winners run again with the new fixtures. Each result table retains the original run or seed label. The 128 free impacts are 64 configurations and their mirrors, using split 1. The three-support summary requires a completed run, continuous three-way support during the final 8 ms, at most 5% RMS residual force and at most 0.1 mm/s RMS speed. A model can meet that count and still have the wrong sink depth. Use the [full pocket records](results/pockets.csv) for absolute sink error.

[Two-second tests](Creep.cpp) compile each exported C++ header and run three additional [pockets](Pocket.md) and three [plate tests](Incline.md). An independent replay of the same prefix supplies the 100 ms observation. The long run is uninterrupted. Pockets also require mean sink within 10% of the static solution. Drift compares 8 ms mean positions. A zero value indicates no change at numerical precision. The fixtures use fixed supports and fully deterministic loads.

## GPU and parity

[Axial.hlsl](Axial.hlsl) assigns one thread to each of the 104 axial tests. [AxialGPU.h](AxialGPU.h) inserts the same generated network and force decoding used in the timed kernel. State is indexed by pair, with a zero initial history on contact birth. The shader integrates all 8,000 steps locally, so the predictions affect the next overlap and speed. The archived [GPU results](results/gpu_loads.csv) preserve failures and settling decisions. This checks normal support in single precision. It does not establish GPU parity for the million-step shear tests.

Timing uses D3D11 hardware timestamps and seven 64-step repeats after warm-up on the RTX 5070 Ti. The shader processes eight distinct histories repeated over 131,072 slots. [Held-out timings](results/heldout.csv) exclude grid building, feature assembly, neighbour matching, integration, rendering, compilation and transfer. The [CPU parity run](results/parity.txt) covers all six new winners and two historical models. All raw network outputs matched EXACT across 1,088 steps per genome. Timing can affect search order and vary between runs.

## Reproduce on Windows

Use PowerShell, Node 18+, LLVM-MinGW with clang++, CMake, MinGW Makefiles and a hardware D3D11 device. See [build notes](../../../../Research/EXAMM-pilot/README.md) for the local EXACT checkout. The tested upstream commit was `16c19994e5cab1869fd50ec7b2a78edc62af8b32`. The build makes a working copy and keeps the upstream checkout unchanged.

From this directory run the following commands. Use fresh search and archive folders for every repeat.

```powershell
$build = "../../../../Checks/FitnessBuild"
$search = "../../../../Checks/RestSearch01"
$archive = "../../../../Checks/RestResults01"
./Build.ps1 -Build $build
node Run.cjs "$build/RestSearch.exe" $search 1000 3037 5167 7919
./Finish.ps1 -Build $build -Search $search -Archive $archive
```

To check existing results without retraining, run `node Verify.cjs results`. Run `node Report.cjs results` to check the extra tables and regenerate the HTML comparison. To repeat just the long holds from the archived headers use `./Creep.ps1`. Custom compiler paths can be passed with `-Compiler` to the PowerShell scripts.

For standalone C++17 integration include one exported model per translation unit.

```cpp
#include "results/slope-5167/Model.h"
#include "Stick.h"
rest::Stick<ContactModel> contact{}; // one persistent instance per active pair
// Call contact.reset() at birth, then contact.step(x) every 2 µs.
// Multiply the returned fn and ft by 0.032 to obtain newtons.
```

The [input scaling](../reference/README.md) and the contact lifetime are part of this interface. A raw slope header's first output encodes stiffness. Its [resolved HLSL file](results/slope-5167/Resolved.hlsl) implements the replay interface and requires the same history layout. The game dispatch uses different buffers and timesteps.
