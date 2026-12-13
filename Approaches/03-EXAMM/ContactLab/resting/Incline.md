# Can friction hold one grain between vertical plates?

[Incline.h](Incline.h) tests a frozen normal **and** shear model. Two stationary vertical plates squeeze a sphere. Gravity pulls it down, and only friction can hold it up. A short impulse changes both falling speed and spin. A successful response restores the correct displacement and both support forces with little residual motion.

## Fixture

The moving sphere starts at rest with no stored shear. Its centre stays on the midplane. A frictionless guide takes any difference between the two normal reactions without supplying vertical support or torque. The sphere can translate vertically and rotate about an axis perpendicular to the drawing plane. Plate separation is constant. This idealized fixture represents a confined contact, with no walls or constraints added to the simulator.

- Use the five smallest [Sift sieve midpoints](../../../../Documentation/Measurements.md) at 1,600 kg/m³ grain density. A solid sphere of mass m and radius r has inertia 0.4mr² and weight W = 9.80665m in SI units.
- The normal stiffness is 220 N/m, tangential stiffness 121 N/m, damping ratios 0.15 and 0.065 and friction coefficient μ = 0.50. These are synthetic choices within the [contact generator's ranges](../reference/README.md).
- Set the analytical two-wall friction capacity to C times the weight, with C = 2.4, 4 or 8. The desired normal reaction per plate is N = CW/(2μ). Compression per side is δ = N/kₙ. The plates sit at x = ±a with a = r − δ. Each plate transmits shear at that lever arm.
- The [fixed-wall reduced mass](https://docs.lammps.org/fix_wall_gran.html) is m. The sphere-pair model lacks a wall flag, so both radius features use r as a proxy. This evaluates transfer to a new geometry. The learned model receives constant positive compression and zero normal velocity, even if its predicted normal force drops to zero.

## Dynamics

Take positive y downward and positive spin into the page. Let s = −1 on the left and +1 on the right. Each local tangent comes from rotating its outward horizontal normal toward the positive sense of spin. Local slip speed is u = s v + aω. The downward force from local shear T is sT, and torque about the centre is aT on **both** sides. Summing the two contact powers gives the same result in either frame, since T u = (sT)v + (aT)ω.

Each side owns an independent, initially reset model state for the full trajectory. The model receives the [11 scaled features](../reference/README.md). Restore both outputs in newtons by multiplying by 0.032. Clamp the normal force to nonnegative values and clamp shear to ±μ times that predicted normal force. A model that inflates its normal force to avoid slipping still incurs normal error.

The analytical control uses [linear tangential displacement history](https://docs.lammps.org/granular_tangential_models.html) with the [ContactLab spring update](../fitness/Impacts.h). Each spring accumulates u Δt. Its trial shear is −kₜ ξ − 2ζₜ√(kₜm) u. After clipping, correct ξ to reproduce the projected force. With sticking contacts, zero spin and equal loads, both global shear forces must approach −W/2. The equilibrium drop is y₀ = W/(2kₜ).

Advance velocity and spin from the summed forces and torques, then drift the centre, in 2 µs steps. Define U = y₀√(2kₜ/m). At 14 ms add 0.28U to v and 0.50U/a to ω before the drift. Both histories persist. The next slip sample covers the preceding drift including the kick. Run to 40 ms and measure the last 8 ms.

## Output and decision rule

Call `rest::inclineHeader(csv)` once and `rest::inclines(name, prototype, csv)` once per model. Use `fit::impact_detail::Teacher{}` for the analytical reference.

| CSV fields | Interpretation |
|---|---|
| run, case, diameter_mm, compression_um, capacity_ratio, weight_uN | Frozen resolver and zero-based case. Each increasing size has three increasing squeeze levels. |
| status, elapsed_ms | `ok` indicates completion. `nonfinite` stops on invalid predictions or states. `runaway` stops at absolute vertical excursion above r/2 or either contact speed above 2 m/s. Early exits have blank tail fields and settled = 0. |
| peak_drop_um, peak_spin_rad_s | Largest absolute vertical displacement and angular speed observed. |
| sliding_fraction, tail_sliding_fraction | Fraction of contact evaluations at or beyond the Coulomb limit within 10⁻¹² relative tolerance, overall and in the tail. This includes projections made inside the resolver and loss of normal support. |
| tail_support_rmse | RMS net vertical force divided by W, including gravity. Equal and opposite errors can cancel. |
| tail_share_rmse, tail_normal_rmse | RMS of each contact's relative error about its individual vertical target −W/2 and normal target N, pooled over both sides. |
| tail_speed_mm_s, tail_spin_rad_s, tail_surface_mm_s | RMS centre speed, angular speed and pooled local contact speed. The last includes translation and rotation. |
| tail_drop_um, target_um, tail_drop_rmse | Mean signed drop, y₀ and RMS drop error divided by y₀. |
| settled | One for a completed run with zero tail clipping, at most 10% relative RMS error in each of shear share, normal force and drop, and RMS surface speed at most 0.05U. These are diagnostic thresholds. |

**Scope.** This is a planar test of a symmetric sphere with two uninterrupted contact histories. Opposite tangents expose sign errors and the spin impulse breaks the initial symmetry. Without clipping the linear translation and rotation equations decouple. The three squeeze levels give nearly identical analytical translation for each size. The 15 configurations are related stress tests. They cannot establish performance for rolling across new neighbours, rotating contact frames, a dense bed or real litter.

## Control checks

In C++17 tests all 15 analytical cases settled with zero clipping throughout. At the slowest size the worst relative drop RMSE was 0.00001127 and the worst shear share RMSE was 0.00001122. Halving the analytical step from 2 to 1 µs changed the peak excursion by at most 0.00491% of the 0.5 µs reference peak. From 1 to 0.5 µs the change was at most 0.00328%. Learned updates always represent 2 µs.

A separate model implementing the spring through the normalized inference interface passed all 15 cases. A zero-support model and a model returning permanently excessive positive shear triggered the runaway cutoff in every case. NaN outputs triggered the nonfinite cutoff. The analytical convergence check can be repeated with this program from the same folder.

```cpp
#include "Incline.h"
int main(){
    using namespace rest::incline_detail;
    for(int i=0;i<5;i++)for(double C : {2.4,4.,8.}){
        Rig c(i,C);
        auto a=solve(c,Teacher{}), b=solve(c,Teacher{},2), d=solve(c,Teacher{},4);
        if(!a.settled || !b.settled || !d.settled || a.clipped || b.clipped || d.clipped ||
           a.share>1.2e-5 || a.dropError>1.2e-5 ||
           std::abs(a.peakDrop-b.peakDrop)>5e-5*d.peakDrop ||
           std::abs(b.peakDrop-d.peakDrop)>3.4e-5*d.peakDrop) return 1;
    }
}
```
