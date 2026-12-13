# Estimating the Sand material and grid

[GNS §4.1 and Appendix B.1](https://arxiv.org/pdf/2002.09405) identify Taichi MPM and a 2.5 ms output interval for both Sand datasets. The graph radii describe neural connectivity. The grid, wall response and constitutive parameters below are **inferences from training trajectories** and the public legacy solver. We could not verify an original dataset generation configuration.

| Quantity | Sand | Sand-3D |
|---|---:|---:|
| Original domain on each axis, m | 0.1–0.9 | 0.2–0.8 |
| Grid spacing, m | 0.010 | 1/60 |
| Cells across the translated box | 80 | 36 |
| Wall friction coefficient | 0.20 | 0.50 |
| Nominal microsteps per output | 25 | 25 |
| Shear modulus / density, m²/s² | 136.038 | 136.038 |
| First Lamé parameter / density, m²/s² | 204.057 | 204.057 |
| Internal friction angle | 45° | 45° |

## Reconstructing the estimates

Use the two [training prefixes](README.md) only. Read complete TFRecord payloads as in [Estimate.py](Estimate.py), stacking all `frames(payload, dimension)` for these checks instead of the first seven. Record and frame indices start at zero. Assume metres, seconds, equal particle masses and gravity of −9.81 m/s² on y.

1. **Clock.** Compare displacement over interval k with the average of the two adjacent displacements for freely moving points. Correct y velocity for gravity. Keep points moving faster than 0.3 m/s whose two corrected flanking velocities differ by less than 0.0035 m/s. Median speed ratios at k = 12, 110 and 268 are approximately 0.96, 1.04 and 0.96 in 2D records with eligible points. Both early ratios also occur in 3D. A 0.1 ms step explains the discrepancy. Emulate [MPM::step](https://github.com/yuanming-hu/taichi_mpm/blob/master/src/mpm.cpp#L406-L416) with float32 clocks initially zero, adding 0.0025 to the requested time and stepping while current time + 0.0001 is strictly smaller. Discard the initial setup interval. The next counts are 25 except for 24, 26 and 24 at those three indices.

2. **Grid.** Estimate pre-save positions as `2 p[0] − p[1]` before impact. Histogram pairwise differences between records and locate repeated translations of coincident points. Relative to record 0, Sand records 1 and 3 show offsets (13, −11) and (−19, 5) times 0.010 m. Sand-3D records 2 and 1 show (−6, −4, 1) and (−3, −10, 7) times 1/60 m. Frame-zero minimum separation in uncompressed clouds is about 6.667 and 13.064 mm. These are consistent with [Taichi's Poisson sampler](https://github.com/yuanming-hu/taichi_mpm/blob/master/src/poisson_disk_sampler.h) at 1.5 nominal points per cell, using `r_min^D ≈ c_D dx^D / 1.5`, with c₂ = 2/3 and c₃ = 13/18. Neither separation nor grid spacing establishes a physical litter diameter.

3. **Walls.** Difference the centre-of-mass position, divide by the inferred interval duration and remove accumulated gravity at interval midpoints. Across an isolated sliding impact the ratio of tangential to normal speed change estimates Coulomb friction. Compare each of the first four post-impact intervals with the velocity two intervals before contact. Sand record 4 near frame 6 gives 0.2007, 0.2012, 0.2003, 0.2002. Sand-3D record 0 near frame 15 gives 0.5001, 0.4989, 0.4976, 0.4964. Sticking, simultaneous impacts or changing slip direction can bias this estimate.

4. **Material.** Start from [Taichi SandParticle](https://github.com/yuanming-hu/taichi_mpm/blob/master/src/particles.cpp#L527-L606), which uses Hencky strain, a Drucker–Prager projection, zero cohesion and plastic volume correction. Test its Lamé constants with a trial density of 1,000 kg/m³. Only the ratios above are identifiable here. Compare the 40°, 45° and 50° friction angles using short impact replays. The 45° choice gives `α = √(2/3) 2 sin(φ)/(3 − sin(φ)) ≈ 0.5036`.

## Short replay check

For the calibration check use double precision, [quadratic MLS-MPM transfers](https://github.com/yuanming-hu/taichi_mpm#readme), initial elastic F = I, affine C = 0 and log plastic volume J = 0. Seed at frame f with `v = (p[f] − p[f−1]) / 0.0025 + g (0.0025 − 0.0001)/2`. At each microstep, cancel incoming normal velocity at wall nodes and reduce tangential speed by at most wall friction times incoming normal speed. Use the inferred clock above. After gathering grid velocities, apply the following spectral update with D spatial dimensions.

```text
U, s, Vᵀ = svd((I + dt C) F)
e = log(max(abs(s), 1e-4))
z = sum(e) + J
d = e − z/D
if z ≥ 0
    J = z
    e = 0
else
    J = 0
    e = e − d max(0, ||d|| + (1 + 0.75 D) α z) / max(||d||, 1e-9)
F = U diag(exp(e)) Vᵀ
stress_per_density = U diag(272.076 e + 204.057 sum(e)) Uᵀ
next_transfer_affine = C − 4 dt stress_per_density / dx²
```

Measure `sqrt(mean_particles(||predicted − recorded||²))` six output intervals after the seed. Sand record 3 from frame 5 gives 0.047 mm. Sand-3D record 0 from frame 12 gives 0.045 mm and record 2 from frame 14 gives 0.040 mm. On Sand record 3, averaging the six per-frame errors gives 0.016 mm at 45° and about 0.39 mm at either 40° or 50°.

These checks cover short training impacts only. [Continuum.cpp](../../Continuum.cpp) uses constant 25-step intervals, a fourth-order series near identity for the elastic left Cauchy–Green tensor update, and EXAMM-modulated residual restitution and friction at occupied boundary nodes. Its rollout errors must be measured separately. The bulk constitutive law is analytical.
