# Friction sensitivity

Run `python -B Train/sensitivity.py` from the approach directory with NumPy and CPU PyTorch. The script reads frozen `Train/weights.json` and replaces [sensitivity.csv](../Results/sensitivity.csv). The final weights have SHA256 `162c02beb84aec783641ea951b0d099e5c0bad55767d63b582e3a123d64aeb70`.

The synthetic test fixture uses seed 16033 and 30 histories of 48 steps each (120 ms). Wall and grain-pair contacts each have three histories per family covering sliding, rolling, ramp, cyclic and pulsed loads. Each history runs eight times with identical initial motion and forcing. Each low/high pair varies one network input while the others stay at static 0.49, absolute sliding 0.3332, surface factor 0.77 and rolling 0.032. The static sweep holds **absolute sliding** fixed, so its ratio to static changes. Both teacher and recurrent model advance their own states.

Travel integrates absolute relative translation speed. Slip integrates the absolute difference between translation and rolling surface speeds. Each effect is high minus low in mm. The CSV gives mean effects, mean absolute error of the effects and maximum absolute speed change across both predicted speed channels. The table counts both metrics across 30 histories per input.

| Input | Low to high | Direction matches / informative | False responses / below threshold |
|---|---|---:|---:|
| Static | 0.37 to 0.83 | 14/19 | 13/41 |
| Sliding | 0.2107 to 0.4312 | 25/29 | 14/31 |
| Surface factor | 0.43 to 1.25 | 16/19 | 4/41 |
| Rolling | 0.006 to 0.10 | 42/43 | 17/17 |

An informative teacher effect has magnitude at least 0.05 mm. A match requires the same sign and a model effect reaching that threshold. A false response crosses the threshold when the teacher stays below it. This cutoff is a diagnostic choice. The counts share histories and depend on that choice.

Higher rolling resistance reduced travel in all 30 histories for both methods. Mean pair travel fell 9.32 mm in the model and 9.27 mm in the teacher. The surface factor left every grain-pair speed bitwise unchanged because of the explicit wall mask.

Compared with the [initial fit](../Results/initial-sensitivity.csv), refinement reduced false responses from 89 to 48 of 130 while direction matches fell from 102 to 97 of 110. Mean predicted pair travel under higher static friction changed from +0.324 mm to −0.030 mm, close to the teacher’s −0.029 mm. All 17 small effects of rolling resistance on slip still exceeded the diagnostic threshold. These synthetic development cases motivated refinement and provide no independent bulk validation.
