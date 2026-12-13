# Grain mass and rotation

Run `python -B Material.py` from this directory with Python 3.10 or later. [Material.py](Material.py) reads the initial grain states in the [EXAMM - 5 manifest](../../08-EXAMM-5/Data/manifest.csv), fits the training rows only, evaluates each split and generates [Material.h](Material.h) and [material.json](material.json).

The training set contains 900 grains in 66 cases with varying radii and densities. Regressing log(mass / density) on log(radius) gives a slope of 3.0000000000000013. When the slope is within 10⁻⁸ of a small positive integer the exporter uses repeated multiplication. Averaging mass / (density × radius³) and multiplying by the most common training density of 1,600 kg/m³ gives **6,702.064327658225 kg/m³**. Averaging mass × radius² / recorded moment of inertia gives **2.5** for converting tangential speed change to angular speed change per radius.

The validation and test sets each contain 450 grains in 33 cases. On both sets, the maximum relative errors in density-adjusted mass and spin were below 5 × 10⁻¹⁶ in double precision. Simulating the exported float32 multiplies gave maximum relative mass error below 9.24 × 10⁻⁸ after normalizing the observations to the nominal density.

Use `massScale() * materialShape(r)` for radius in metres at the nominal density. C++ telemetry can use `calibratedMassScale` to preserve double precision. The runtime coefficient assumes homogeneous material. Mixed-density grains require multiplying by their density divided by 1,600. Omitting this adjustment on the varied-density test cases produced up to 32.88% relative mass error. The fit recovers synthetic reference relationships and supplies no independent measurement of actual litter.
