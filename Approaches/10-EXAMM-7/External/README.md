# EXAMM - 7 external acceleration and wall response

[Training](Train.py) · [Weights](weights.json) · [Export](Export.py) · [Shared HLSL and C++ implementation](Model.hlsl) · [Held-out results](evaluation.json) · [Stability probe](Check.cpp)

The external model estimates a uniform acceleration and two direct impulse magnitudes per unit grain mass. It operates on a local surface contact. The caller supplies geometry, a normal, wall motion, a slip direction and a material descriptor. The same decoder can be used on a floor, tray side, moving basket face or aperture rim. It has no tool identity or global shape input.

## Observations

The [EXAMM - 6 manifest](../../09-EXAMM-6/Data/manifest.csv) assigns whole simulations to training, validation and test. The training program opens only training and validation cases. The 48 training cases contribute 3,698 moving-plate and support candidates, including separated candidates with zero impulse. The 18 validation cases contribute 1,255 candidates. The 30 test cases reserve mixed openings, diagonal slots or chirped motion. These references are synthetic DEM observations, with no measured cat-litter material samples.

- **Flight.** Align initial and successive recorded velocities by grain and frame. Keep intervals with zero plate contact ticks and zero net grain-to-grain linear and angular impulse. A componentwise median of 3,874 training velocity differences divided by their interval learns the constant vector (0, −9.80665, 0) m/s². Its maximum vector error over 2,780 held-out intervals is 1.64 × 10⁻⁸ m/s² or less. This recovers the source simulator's fixed acceleration. The inference head stores three fitted biases.
- **Fixed planes.** [001 training](Inputs/001-Fixed-Planes-Train/input.json), [002 validation](Inputs/002-Fixed-Planes-Validation/input.json) and [003 test](Inputs/003-Fixed-Planes-Test/input.json) regenerate 4,096, 1,024 and 1,024 independent initial conditions respectively. Row order within each seeded batch identifies the impact. Each trial is one sphere against a static floor or vertical wall. Closing speeds span 0–2 m/s, slip 0–3 m/s, radii 0.55–1.30 mm and intervals 1/480, 1/960 or 1/1920 s. The test uses descriptors 0.53 and 0.38. This tests interpolation on new inputs for familiar planar geometries.
- **Static reference.** The planar integrator resolves 1,042 semi-implicit steps per interval with the fitted acceleration, density 1,600 kg/m³, normal and tangential stiffnesses 220 and 121 N/m and damping ratios 0.15 and 0.065. A sliding spring is limited by Coulomb friction. Surface slip combines translation and rotation through the solid-sphere factor 3.5. Slip along a vertical side begins downward. Rolling resistance, multiple contacts and changes of normal are excluded in this augmentation.

## Learned outputs

`wallResponse` expects seconds, metres, m/s and rad/s. Gap is signed distance minus radius at the start of the interval. Positive closing velocity points into the surface. Slip is the nonnegative relative surface speed including spin. Angular speed belongs to the solid. Clearance is nearby opening width or 0.020 m, packing counts nearby grains and pressure sums normalized positive overlaps.

The feature vector adds two recurrent traces of clipped closing speed and pressure to the eleven scaled inputs. Reset both on separation or change of contact identity. A validation search over decay 0.65 and 0.20 selected 0.20. Dense layers of 16 and 8 rectified units predict the normal and tangential impulse divided by mass, in m/s. Targets come from the integrated contact impulses. Adam trains the weights with fourfold tangential squared-error weighting and a factor of `(0.075 + normal target)^−0.72`. Validation selects the checkpoint. The external head uses a fixed architecture with a small decay search, separate from contact-network evolution.

The third output estimates a friction ceiling. Within ten material bins, keep contacts with normal impulse per mass above 0.005 m/s and slip above 0.01 m/s. Fit a line through the median descriptors and median tangential-to-normal impulse ratios of each bin's upper decile. This recovers almost the identity mapping because the synthetic simulator uses the descriptor as its Coulomb limit. It cannot identify an unknown material from motion alone.

## Held-out errors and stability

[Verify.py](Verify.py) measures raw decoder outputs before the runtime constraints. Both errors below are mean absolute errors in m/s.

| Test subset | Rows | Normal | Tangential |
|---|---:|---:|---:|
| Reserved plate cases | 2,142 | 0.03303 | 0.00927 |
| Positive plate impulses | 852 | 0.07529 | 0.02214 |
| Plate cases with memory disabled at inference | 2,142 | 0.03421 | 0.00874 |
| Fixed planes | 1,024 | 0.04144 | 0.01688 |
| Fixed floors | 495 | 0.03940 | 0.01980 |
| Fixed sides | 529 | 0.04336 | 0.01415 |

Memory reduced normal error slightly and increased tangential error. The worst plate errors were 4.55 and 1.74 m/s. Coefficient MAE against the descriptor was 0.000106 on plates and 0.000115 on fixed planes. Raw shear exceeded the predicted friction limit in 88 plate and 231 fixed-plane rows. Callers must limit impulses before applying them.

The standalone CPU probe checks the actual exported include over 100,000 random states, including conditions outside training. It bounds normal impulse per mass to twice the positive closing speed and tangential impulse per mass to the smaller of the Coulomb ceiling and slip divided by 3.5. All outputs stayed finite and memories bounded. At least one bound activated in 80,301 cases. The largest post-bound contact-frame kinetic-energy gain was 0 J/kg. A ten-second 7 cm single-grain drop with positional projection at 480 Hz showed zero peak gap over the final second, with **0.01456 m/s residual peak speed**. Projection masks that remaining jitter. These are isolated checks. They do not establish packed-bed stability, GPU speed or full-simulation accuracy.

## Free-flight displacement at runtime

[Flight.py](Flight.py) independently regresses the three components of displacement against the initial velocity times the interval and the observed velocity change times the interval. The [two coefficients](flight.json) are shared across axes. The [deployed model](Flight.hlsl) uses the fitted acceleration to predict the velocity change. Held-out component RMSE on 2,780 contact-free transitions decreased from 7.63 µm with the end velocity rule to 0.00202 µm using the recorded initial and final velocities. This measures the displacement fit before rendering, float position rounding or a long rollout.

The GPU first predicts a candidate endpoint for detecting collisions. It accepts the free-flight displacement only when no grain contact, solid contact or support is present. Using the free-flight model to predict all contacts broke load stability on three of fourteen columns at one additional grain weight. Conditioning on the previous contact history alone still failed at two additional weights. The final policy uses the current contact set. [Kernel checks](../Results/kernel.txt) cover the single-step displacement, unsupported touching columns and four loads. A narrow grazing contact can still fall between endpoint samples.

## Reproduce

Run from this folder with Python 3, NumPy and a C++17 compiler. The first two steps regenerate the checked-in weights and include. Repeated local training and evaluation produced identical weight and result file hashes.

```powershell
python -B Train.py
python -B Export.py
python -B Flight.py
python -B Verify.py
clang++.exe -std=c++17 -O2 -static Check.cpp -o "$env:TEMP/External7Check.exe"
& "$env:TEMP/External7Check.exe"
```
