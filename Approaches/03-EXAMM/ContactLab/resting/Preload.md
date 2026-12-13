# Loaded two-grain training contacts

A static contact can have a nonzero supporting force even when both observed velocities are zero. [Preload.cjs](Preload.cjs) adds 20 short histories to show this equilibrium and the response to changing load. The files use the same [contact features, scales and force law](../reference/README.md) as the original driven contacts.

Run from this folder with Node.js 18 or newer. The destination may already contain the original training and validation files.

```powershell
node Preload.cjs ./extra
```

The generator writes only `train37.csv` through `train52.csv` and `valid09.csv` through `valid12.csv`. It creates missing directories and checks existing output files for identical content. It has no dependency on test data. Each file contains one uninterrupted 64-step history, with 2 µs per step and 14 fractional digits per value. Reset recurrent state at the start of each file. The first 11 columns are normalized instantaneous inputs. The last two are same-step normal and signed tangential force divided by 0.032 N.

## Samples and separation

| Split | Files | Steps | Quiet equilibria | Sticking steps | Sliding steps | Normal force range |
|---|---:|---:|---:|---:|---:|---:|
| Training | 16 | 1,024 | 4 | 982 | 42 | 16.06–1,041.67 µN |
| Validation | 4 | 256 | 1 | 240 | 16 | 83.14–603.20 µN |

Each of the 40 mobile spheres has a distinct radius. Diameters are drawn uniformly within the selected sieve class, excluding a 0.005 mm band on either side of the geometric mean used in the other tests. The highest interval ends at 3.16 mm here to keep each normalized radius below one. The schedule covers all seven classes. The table in the script fixes the order, loading schedule, initial fraction of equilibrium compression and tangential drive. A seeded 32-bit linear congruential generator draws dimensions and material coefficients separately for each file. Validation uses separate seeds and configurations.

The four quiet training contacts are followed by four initially underloaded or overloaded pairs without shear, four with a change in axial load and four with a prescribed surface motion. Validation has one resting contact, one initially underloaded contact, one step change and one unloading contact with shear. These single-contact fixtures have freely moving normal coordinates and no fixed support, stacked grains or three-support pockets.

## Applied forces and integration

A is the lower grain and B the upper. The solid sphere density is 1,600 kg/m³. The overburden calculation uses bulk density 960 kg/m³, projected area of the upper grain, effective depth from 1 to 50 mm, and gravity 9.80665 m/s². This is a controlled axial force estimate. An actual bed distributes its weight over multiple contacts.

```text
mass(r) = 1,600 × 4πr³ / 3
mred    = mA mB / (mA + mB)
load    = mB g + depth × 960 × g × π rB²
```

Both spheres start at rest. Initial overlap is 0.35–1.20 times the equilibrium value `load / kn`. The load remains constant or changes at step 12, either abruptly or over a half-cosine ramp. An external actuator applies equal and opposite axial loads toward the contact, keeping the centre of mass stationary. Gravity is already included in this equivalent load. Upward speed is positive.

```text
vn       = vA − vB
Fn       = max(0, kn δ + 2 zn √(kn mred) vn)
vA_next  = vA + (load − Fn) Δt / mA
vB_next  = vB − (load − Fn) Δt / mB
δ_next   = δ + (vA_next − vB_next) Δt
```

The relative acceleration is therefore `(load − Fn) / mred`. Each row records the state and reference forces before advancing the normal speeds. Normal stiffness is sampled within 115–295 N/m, with tangential stiffness 42–78% of normal. Damping ratios are 0.065–0.19 normal and 0.018–0.075 tangential. Friction is 0.31–0.72.

For shear cases an external guide prescribes relative surface slip. A half-sine pulse, an eleven-step pause and a smaller reverse pulse exercise tangential memory. Peak slip is at most 15 mm/s. The initial tangential spring displacement is zero. The reference law advances it by `vt Δt`, forms the spring-dashpot force and clips that force to ±`mu Fn`. On sliding, the spring displacement is corrected to the clipped force. No angular equation of motion is fitted to this prescribed drive.

## Checks and limits

Independent regeneration produced byte-identical files. Replaying both force laws from the rounded CSV inputs across all 1,280 rows gave maximum absolute differences of 2.02 × 10⁻¹⁶ N normal and 1.76 × 10⁻¹⁶ N tangential. The greatest overlap was 8.94 µm and the maximum step ratio `Δt √(kn / mred)` was 0.0421 or less. Reconstructing the external depth from successive velocities recovered 1–50 mm within 10⁻⁸ mm.

All 128 µs windows maintain positive compression and nonzero normal load. They cannot establish long-term stability, correct release, force sharing among neighbors or whole-bed performance. The separate resting tests address sustained loading and multi-contact support.
