# Inferring coefficients from synthetic motion

Run `python -B Train/identify.py` from the approach folder after fitting. The frozen response model sees the 11 test materials through repeated trials with unknown coefficients. Each of three folds fits 20 experiments per material and predicts the other 10 (groups 0–9, 10–19 or 20–29). Every fold holds out both wall and grain contacts. The optimizer receives initial motion, known loads, drive, contact type and measured translation and rolling surface speeds. It starts at the same range midpoints for every profile and runs 120 Adam updates. True coefficients enter scoring and the known-input control only.

[Identification](../Results/identification.csv) records each fold, the mean estimate, and out-of-fold joint speed RMSE. Mean absolute coefficient errors across the 33 fits were **0.126 static, 0.050 sliding, 0.131 surface multiplier and 0.00152 rolling**. The first three estimates are unreliable. Different coefficients can reproduce similar motion, particularly when sliding never starts or wall friction only exposes a product. The fit can absorb forward prediction errors. This experiment assumes known loads and noiseless spin measurements.

[Events](../Results/onset.csv) records absolute travel and the first of three consecutive samples with slip speed at least 5 mm/s on ramps, or both speeds within 10 mm/s of rest on slides. Blank times indicate no qualifying event in 120 ms. These exploratory thresholds measure observable motion. They do not locate the teacher’s internal yield transition.

| Event | Inputs | Teacher events / 66 | Predicted / 66 | Both | Timing MAE if both (ms) | Travel MAE, all cases (mm) |
|---|---|---:|---:|---:|---:|---:|
| Ramp slip | Known | 53 | 54 | 49 | 11.58 | 0.718 |
| Ramp slip | Estimated | 53 | 54 | 48 | 10.47 | 0.710 |
| Slide stop | Known | 15 | 16 | 15 | 5.17 | 0.891 |
| Slide stop | Estimated | 15 | 15 | 15 | 4.00 | 0.739 |

The estimated model reports six false ramp events and misses five. Short one-dimensional trials cannot establish full-bed or physical-material calibration.
