# Talus sphere interaction

[Interactive solver](../Impact.cpp) · [Original Talus](../README.md) · [Native test](Check.cpp) · [Build](../../../Tools/Build-TalusImpact.ps1)

TalusImpact.dll shares the original CPU height field, scoop and discrete airborne grain code. The original Talus.dll remains available for benchmark replay. On a tool change, the field and existing airborne grains persist. Removing a loaded scoop transfers its supported grains into flight at their current positions with their original sizes. Reintroducing the scoop starts motion at the new pose so it cannot sweep the intervening space.

The sphere advances at intervals of at most 2.5 ms. It contacts the rounded tray and raised rim, clips occupied columns at its lower surface and limits avalanches back into the footprint. A small fraction of displaced bulk becomes whole airborne grains. The remainder spreads over an annulus weighted toward nearby cells, normalized over the valid tray area. Airborne grains use Talus's existing gravity and deposition rules. A collision with the sphere redirects them outward.

The sphere uses 850 kg/m³ effective density. A bearing pressure of 680 Pa over the occupied contact area opposes downward motion. Drag depends on the displaced mass. These empirical coefficients and the ejection fraction are uncalibrated. The bed cannot represent a subsurface void or a resolved grain contact graph. The response omits sphere spin and exact momentum conservation.

## Verification

Run `./Tools/Build-TalusImpact.ps1 -Compiler clang++.exe -Check` from the project root with LLVM-MinGW. The test loads the built DLL and exercises the public exports before installing it into the project.

With seed 29, 15 impacts and five paired tool changes passed the native check. All zero-time changes preserved the displayed particles byte for byte, including removal of a loaded scoop. The first impact displaced 22,779 height-field surface samples vertically by over 1 mm. All 39,447 loose grains from the final scoop test settled. The largest measured mass drift was 1.44 × 10⁻¹² kg. The surface samples form two visual layers on the rendered height field.
