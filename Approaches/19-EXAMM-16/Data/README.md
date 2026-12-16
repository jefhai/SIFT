# Contact data

[contacts.py](contacts.py) integrates a tangential sphere contact in double precision. A grain against a wall uses the grain mass. A pair uses reduced mass, relative translation and summed rolling surface velocity. Radii are uniform from 0.55 to 1.53 mm and density is 1,600 kg/m³. A fixed normal preload, extra compression and prescribed impacts determine the normal force. The tangential teacher uses a history spring (16.2 N/m), damping, static yield, kinetic friction and rolling torque. Each 2.5 ms sample uses 32 substeps. All 48 samples are saved in float32. The trials reduce contact to one tangent axis and prescribe normal loading. They do not simulate a complete 3D pile.

Each split contains slide, roll, ramp, cycle and pulse histories with both wall and grain contacts. A group repeats one initial condition, forcing and load history across material profiles. Cases in a group are correlated.

| Manifest | Forcing seed | Groups × profiles | Histories | Use |
|---|---:|---:|---:|---|
| [Train](Manifest/train.csv) | 16021 | 60 × 45 | 2,700 | Initial fit |
| [Validation](Manifest/valid.csv) | 16031 | 20 × 11 | 220 | Width and checkpoint selection |
| [Development test](Manifest/test.csv) | 16033 | 30 × 11 | 330 | Early diagnosis, inverse trials and HLSL parity |
| [Paired training](Manifest/paired-train.csv) | 16021 | 60 × 32 | 1,920 | Additional paired profiles on the training fixtures |
| [Paired validation](Manifest/paired-valid.csv) | 16031 | 20 × 16 | 320 | Material effect error on validation fixtures |
| [Audit](Manifest/audit.csv) | 16057 | 50 × 11 | 550 | Frozen model check with new forcing and coefficient values |

Run these commands in the approach directory to recreate the individual inputs in an output folder of your choice. The fitting scripts use the same seeded generators in memory. Each split has its own numbered folders such as `00001-Slide-Wall` and a manifest. The paired fixtures go inside `paired/train` and `paired/valid`.

~~~powershell
python -B Data/contacts.py Inputs
python -B Train/refine.py --archive Inputs/paired
~~~

Each folder contains `input.json` with material coefficients, radius, peer radius, sample interval and fixture identifiers. The 48 × 12 matrix in `trajectory.npy` has these columns in order.

| Zero-based index | Measurement |
|---|---|
| 0–3 | Static friction, absolute sliding friction, surface multiplier, rolling resistance |
| 4 | Wall indicator |
| 5 | Extra depth in mm times the sum of inverse cubed radii in mm⁻³ |
| 6 | Prescribed normal approach impulse per unit mass (m/s) |
| 7 | External tangential speed increment (m/s) |
| 8–9 | Translation and rolling surface speed before the contact update (m/s) |
| 10–11 | Translation and rolling surface speed after the contact update (m/s) |

The audit script checks that static, sliding, sliding-to-static ratio, surface multiplier and rolling values are individually disjoint from earlier material profiles. The audit shares the same teacher family and cannot detect its modeling errors.
