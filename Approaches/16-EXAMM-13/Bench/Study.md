# Full-bed pilot lifts

[Pilot measurements](../Results/Pilots.csv) · [Aggregation](Study.py) · [Capture](Lift.cpp) · [Contact analysis](Detail.py)

Each row describes **one** automatic lift of the same initial 1,850,398 grains. The scoop rises 104 mm in 400 ms and stops abruptly. The two slat counts use separate runs. Capture uses eight 480 Hz ticks per frame. The first two comparators come from the earlier lift audit using SIFT’s local TRACE and EXAMM‑12. These lifts informed model selection. They provide neither an independent test nor a reference for how much material should be picked up.

The stop, +33⅓ ms and +400 ms columns use the phase-aligned scoop pose. Mass sums grain centres above the deck in its 106 × 128 mm footprint, including airborne grains and grains above slots. P95 measures the 95th percentile centre height relative to the deck. Membership can change. The change columns subtract the stop reading from the +33⅓ ms reading. The deep10 percentage counts each grain’s mass once if any peer overlaps it by more than 10% of the sum of their radii, divided by the footprint mass.

**MiddleTrial** is the packaged candidate. With 12 slats its P95 rose by 5.23 mm while footprint mass fell by 3.14 g over the first 33⅓ ms. With 21 slats the changes were +7.23 mm and −2.87 g. The visible rise persists. PooledTrial had less deep overlap at the stop on both lifts, but more at +400 ms. Pickup amounts varied substantially across candidates.

## Reading the variants

- Width08 and Width12 change the previous head width to 0.8 and 1.2 mm. Core08, Fixed, Learn and Mix use the [endpoint refits](../Train/Core.md) with the raw 0.8 mm deployment, fixed, learned and transport variants respectively.
- J, S and R identify Joint, Search and Refit runs. Suffix 1 uses jointly fitted exchange weights. Suffix 2 retains the previous exchange weights.
- AnchorTrial through D12Trial explore alternative motion and exchange fits. SharedTrial through MiddleTrial use motion-dependent output ranges. The directory names identify archived runs, including intermediate experimental settings. The [final trainer](../Train/Rollout.py) reproduces the selected mode.

The two screen columns report maxima from a **separate** seven-snapshot full-bed run per candidate, repeated across its two rows. Empty cells indicate no screen supplied. Flags identify observed tray leaks, unusually high world-space centres above 500 mm (a diagnostic threshold), and incomplete or invalid inputs. Unflagged rows cannot establish stability between samples.

## Recompute from retained captures

From the scene folder, use Python 3 with the two local capture archives. Raw scratch runs are external to the source tree. Each candidate directory contains a [profile](Profile.py) named `profile.csv` and optionally `Screen/quality.csv`. The baseline file uses the same contact columns. Only records tagged `SOLVER-SLATS-auto-0-1-8` are used.

~~~powershell
python -B Bench/Study.py ../../../Checks/Examm13 ../../../Checks/LiftAudit/contacts.csv Results/Pilots.csv
~~~
