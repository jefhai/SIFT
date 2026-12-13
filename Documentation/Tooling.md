# Tray and scoop

For a quick comparison, try **13 slats**, then repeat the same lift with **21 slats**. The clear width drops from 4.79 to 1.95 mm. At the first setting every model grain size can fit through a slot. At the second, the three largest size classes are wider than the opening.

## Scale and construction

The procedural parts in [Plastic.cs](../Assets/Scripts/Plastic.cs) use millimetres. The mesh builder converts to metres for Unity. Each part has its own origin at the centre of the upper face of its floor. Local Y points up, X spans the width, and the scoop cuts toward positive Z.

| Part | Dimensions |
|---|---|
| Tray interior | 500 × 350 mm, with a 32 mm corner radius. The rim rises 116 mm above the floor. |
| Tray exterior | 530 × 380 mm across the rolled lip. The non-slip foot sits 11 mm below the floor. |
| Depth marks | Every 10 mm from 20 to 100 mm. The first long mark indicates the [50 mm reference fill](Measurements.md). |
| Scoop basket | 106 mm inside width, 112 mm outside width and 128 mm usable length. Walls are 3 mm thick and taper from 42 mm high at the back to 6 mm at the cutting edge. |
| Basket floor | 3 mm thick, with a 12 mm solid heel, 5 mm cross brace and 11 mm bevelled leading lip. The two rows of openings are 49.5 and 50.5 mm long. |
| Handle | The grip arches to a centre height of 143 mm above the basket floor. It has seven raised thumb ribs and a hanging hole 10.4 mm in diameter. |

The scoop measures **298 × 112 mm** in plan with the basket level. Its nose is at Z = +64 mm and its tail at −234 mm. The grip arches upward to clear the tray rim, so this length measures the horizontal projection.

For comparison, the [Modkat Straight](https://modkat.com/products/modkat-slotted-scoop) lists a 300 × 127 mm footprint. The [Catit PIXI](https://www.catit.com/products/litter-boxes-accessories/pixi-cat-litter-scoop/) measures 320 × 150 mm overall, with a 160 × 150 mm scooping surface. Sift's design uses a narrower basket for room to turn in the tray. The manufacturers provide scale references. The handle profile, wall taper and adjustable slot layout are original design choices.

## How the setting changes the openings

With `n` slats, each 3 mm wide, the 106 mm interior contains `n + 1` equally spaced gaps, including one at either wall. The central brace splits each gap into two openings. All quantities below are in millimetres.

    clear width = (106 − 3n) / (n + 1)
    pitch       = clear width + 3 = 109 / (n + 1)
    slat X      = −54.5 + i × pitch, for i = 1 through n

| Slats | Clear width | Openings | Nominal open area of floor |
|---:|---:|---:|---:|
| 5 | 15.17 mm | 12 | 67.1% |
| 11 | 6.08 mm | 24 | 53.8% |
| 13 | 4.79 mm | 28 | 49.4% |
| 17 | 3.06 mm | 36 | 40.5% |
| 21 | 1.95 mm | 44 | 31.7% |
| 23 | 1.54 mm | 48 | 27.3% |

Nominal open area is `(106 − 3n) × 100 / (106 × 128)` of the floor, ignoring the small corner fillets. Modkat gives both 5.0 mm and 0.25 inch for its slot width on the product page. Those numbers differ because 0.25 inch equals 6.35 mm. The 13- and 11-slat settings approximate those respective values.

The [sieve model](Measurements.md) assigns 46.4% of the mass to grains smaller than the 21-slat opening. This is a size check for isolated spheres. The mass that actually falls through depends on how the bed feeds each opening, how long the scoop stays raised and whether other grains obstruct the path.

## Contact geometry

- [Grain](../Approaches/02-Grain/Contacts.hlsl) tests spheres against the moving basket in local coordinates. It uses boxes for the nearest slat, cross brace, heel, leading edge and back wall. Side height depends on the grain's position along the basket. These simplified solids omit the moulded corner radii, slot fillets and sharpened nose profile.
- [Talus](../Approaches/01-Talus/Talus.cpp) cuts a footprint out of a gridded bed and carries material in basket columns. Each size class has an available passage width of `max(0, clear width − diameter)`. The solver estimates discharge through the two rows and approximates how much the tapered basket holds.
- Both approaches confine litter to the rounded tray footprint even above the visible rim. The rolled lip, floor fillet, depth marks and foot have no separate contact surfaces. The handle and hanging eye have no collision response, so the handle can pass through the tray in some poses. The scoop follows the prescribed motion. It does not bend or transmit force back to the operator.
