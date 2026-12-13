# Three supports under a changing load

[Pocket.h](Pocket.h) extends the [single-contact experiments](../README.md) by asking whether one moving grain can distribute load among three neighbours, then settle after a lateral disturbance. No target compression or trajectory is prescribed. All three distances change with the same unknown 3D position. This is a held-out diagnostic for frozen models. The 12 cases cover a designed grid of synthetic conditions.

## Geometry and loading

All four spheres in a case have diameter D. Three fixed support centres lie in the horizontal plane, forming an equilateral triangle of side D. In units of D their coordinates are A = (1/√3, 0, 0), B = (−1/(2√3), 1/2, 0), C = (−1/(2√3), −1/2, 0). The moving sphere starts at rest, exactly touching all three at centre height D√(2/3). It can accelerate in all three axes. Support reactions transfer to the fixed frame.

- The diameter is the geometric midpoint of one of three sieve intervals, 1.19–1.41, 1.68–2.00 and 2.00–2.36 mm. See [Sift's measurements](../../../../Documentation/Measurements.md) and the [bentonite sieve distribution, Table 7](https://patents.google.com/patent/US5775259A/en). Mass is 1,600 × πD³/6 kg with D in metres.
- The downward force W is mg + ρghπD²/4. Here g = 9.80665 m/s², h = 0, 5, 25 or 45 mm of material above the grain, and ρ = 960 kg/m³ from a separate [coarse litter specification, Table 1](https://patents.google.com/patent/EP2040534B1/en). This applies the [weight of a uniform column per unit area](https://www.fhwa.dot.gov/engineering/geotech/pubs/010549.pdf#page=150) over one projected disc. It approximates a load ranging from 0.0179 to 1.655 mN. Real force chains, wall screening and moving upper grains can redistribute it.
- At 8 ms the applied force changes from (0, 0, −W) to (0.08W, 0.03W, −W) and remains there. The direction breaks symmetry between all three supports. This is a deliberately chosen perturbation applied at the centre. The simulated duration is 32 ms with a 2 µs semi-implicit Euler step.

## Contact law

For each active pair the unit normal n points from its support centre to the mobile centre. Overlap δ is D minus the centre distance. Approach speed is −v·n. The solver sums the three normal reactions and external load before updating velocity and then position.

The analytical control uses a [linear spring](https://docs.lammps.org/granular_normal_models.html) and normal dashpot. Force magnitude is max(0, kδ − 2ζ√(km) v·n), with k = 220 N/m and ζ = 0.15. A fixed support gives [effective mass equal to the moving mass](https://docs.lammps.org/fix_wall_gran.html). This is an idealization of a restrained neighbour. The constants are synthetic, chosen within the training ranges.

The learned path uses the [11 scaled features](../reference/README.md) and max(0, 0.032 × fn) N. Each pair owns an independent copy of the same model. Geometric separation erases its state. Zero force while still overlapping leaves it active. The normal-only experiment supplies zero signed slip, kₜ = 0.55k, ζₜ = 0.05 and μ = 0.50. It omits tangential forces and torque. Actual transverse motion changes the next contact normal. A 3D friction law would additionally need a moving tangent frame and spin.

## Reading the CSV

The reference endpoint comes from solving static 3D force balance with the final inclined load. Newton iteration recomputes normals and spring compressions until the net force is below 10⁻⁹ W. With centre distance l, each compressed spring contributes k(D nnᵀ − δI)/l to the negative force Jacobian. The solve checks that all three contacts remain compressed. Analytical vertical shares are approximately 40.9%, 32.0% and 27.1%.

| Columns | Meaning |
|---|---|
| run, case, diameter_mm, depth_mm, load_mN | Model, zero-based case index, size, column height and downward load W. The four depths repeat for each increasing size. |
| status, elapsed_ms | `ok` means the trajectory reached 32 ms. `overlap` stops at compression above 0.1D, `escape` at displacement above 0.25D and `nonfinite` at an invalid force or state. These cutoffs limit excursions. Incomplete cases have blank tail metrics. |
| peak_um, reentries | Largest observed overlap and number of contact restarts summed over all supports, excluding each first touch. |
| tail_speed_mm_s, tail_ripple_um | RMS 3D speed and peak-to-peak vertical motion from 24 to 32 ms. |
| tail_residual, tail_all_three | RMS magnitude of net force divided by W and fraction of tail steps with three positive vertical reactions. |
| share_a, share_b, share_c | Mean vertical reaction on the moving grain from each support divided by W. |
| share_mae | Mean absolute error of each instantaneous vertical fraction against its equilibrium value, averaged across time and supports. |
| sink_um, sink_error_um | Mean downward displacement from the initial touching height and absolute deviation of that mean from the analytical equilibrium. |

All tail observations precede integration at that step. Completion alone says little about settling. Alternating impulses can produce nearly correct mean shares while repeatedly opening contacts. Inspect instantaneous share error, force residual and residual motion together.

## Reproduction and control checks

Include the header from a C++17 test program. The holder should pass a fresh or resettable prototype with value semantics. A CSV file needs a single header before all model calls.

```cpp
#include "Pocket.h"
#include <iostream>
int main(){
    using namespace rest::pocket_detail;
    rest::pocketHeader(std::cout);
    rest::pockets("analytical", Teacher{}, std::cout);
    for(int bin : {1,3,4}) for(int h : {0,5,25,45}){
        Pocket c(bin,h*.001);
        auto a=solve(c,Teacher{}), b=solve(c,Teacher{},2), d=solve(c,Teacher{},4);
        if(std::string(a.status)!="ok" || a.allThree<.99999 || a.residual>6e-5 ||
           a.speed>3.2e-6 || a.shareMae>2.4e-5 || a.sinkError>1e-12 ||
           std::abs(a.peak-b.peak)>4.1e-4*d.peak ||
           std::abs(b.peak-d.peak)>2.1e-4*d.peak) return 1;
    }
}
```

LLVM-MinGW C++17 tests completed all 12 analytical cases with continuous three-way support in the tail. Worst RMS speed was 0.00306 mm/s, worst normalized force residual 0.0000541 and worst share error 0.0000226. Maximum relative changes in peak compression were 0.0391% from 2 to 1 µs and 0.0189% from 1 to 0.5 µs, using the finest peak as denominator. Only the analytical path allows refinement because each learned update represents 2 µs. A zero-force control triggered the overlap cutoff in every case. A NaN output triggered the nonfinite cutoff in every case.
