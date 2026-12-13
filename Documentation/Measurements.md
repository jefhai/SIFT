# How much litter is in the tray?

The reference fill is **about 1.85 million coarse bentonite granules**, occupying **8.71 L** and weighing **8.36 kg**. This is a physical estimate. The number of computational particles used to move that material can differ.

## Tray and fill

[Iwabuchi-Inoue et al., experiment 1](https://www.jstage.jst.go.jp/article/jvms/87/6/87_24-0468/_pdf/-char/en#page=2) used 40, 50 and 60 cm wide boxes, each 35 cm deep with a 5 cm layer of clumping clay. We use the middle footprint as a representative size. It is the arithmetic mean of those three sizes, with no claim about the average of all households.

The simulated plastic tray has a 500 × 350 mm interior with vertical sides and a 32 mm inside corner radius. The rounded corners are a design choice. For a level 50 mm fill, subtract the four corner cutouts before computing volume.

    Area = 500 × 350 − (4 − π) × 32² = 174,120.99 mm²
    V = area × 50 = 8,706,049.54 mm³ = 8.70605 L
    Mass = 8.70605 L × 0.960 kg/L = 8.358 kg

The bulk density comes from a separate [coarse bentonite specification, Table 1](https://patents.google.com/patent/EP2040534B1/en). Its 960 ± 50 g/L range would give 7.92–8.79 kg. Bulk density already includes the spaces between grains.

## From sieve sizes to individual grains

[US5775259A, example 7, Table 7](https://patents.google.com/patent/US5775259A/en) reports a screened and recombined natural sodium bentonite control. The two left columns describe that physical sample. The right columns are estimates based on a spherical grain at the geometric midpoint of each interval.

| Sieve interval (mm) | Mass share | Model diameter (mm) | Count share |
|---|---:|---:|---:|
| 1.00–1.19 | 5.4% | 1.091 | 22.43% |
| 1.19–1.41 | 8.3% | 1.295 | 20.59% |
| 1.41–1.68 | 13.5% | 1.539 | 19.96% |
| 1.68–2.00 | 19.2% | 1.833 | 16.81% |
| 2.00–2.36 | 22.7% | 2.173 | 11.93% |
| 2.36–2.80 | 19.1% | 2.571 | 6.06% |
| 2.80–3.35 | 11.8% | 3.063 | 2.21% |

Assume each size class has the same grain density, so its mass fraction `w` equals its share of solid volume. Assume a packing fraction `φ = 0.60`. This implies an effective grain density of 960 / 0.60 = 1,600 kg/m³. For each interval with edges `a` and `b` in millimetres, use unrounded values.

    d = √(a × b)
    Grain volume = π × d³ / 6
    Grains per class = V × φ × w / grain volume
    Total = sum over seven classes ≈ 1,850,398 grains

This gives about **212,542 grains per litre**. A randomly selected grain has a mean diameter of 1.610 mm and mean mass of 4.52 mg. A sphere with the mean grain volume of 2.823 mm³ has a diameter of 1.753 mm. Cubing the arithmetic mean diameter would bias the count.

## How sensitive is the estimate?

- Each additional millimetre of level fill adds about 37,000 grains.
- Varying packing from 55% to 64% changes the estimate to 1.70–1.97 million. [Research on frictional spheres](https://journals.aps.org/prresearch/abstract/10.1103/PhysRevResearch.3.L032042) motivates this check. Real angular, mixed-size clay can fall outside that range.
- Size grade matters even more. The fine control in [Table 5 of the same study](https://patents.google.com/patent/US5775259A/en) has 30%, 20% and 50% of its mass in 0.42–0.71, 0.71–0.84 and 0.84–1.68 mm bins. The same calculation gives about 25.7 million grains at the same fill and packing.

Sieve openings describe which grains pass through a screen. They cannot determine each irregular grain's volume, the distribution within each bin, or the effects of compaction. A direct check for a specific bag would be to count and weigh several small representative samples, then divide the weight of the filled bed by the measured mean mass per grain.
