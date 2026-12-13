# Stationary scoop and EXAMM - 3 gravity

The update affects Grain, EXAMM, EXAMM - 2 and EXAMM - 3. The six scenes still load separately. Original builds, including EXAMM - 2, are preserved at commit `aaa92d75`. TRACE retains its original geometry, support and learned acceleration. All seven TRACE kernels rebuilt in isolation matched the shipped bytecode.

## Contact changes

[The shared collision routine](../../Approaches/Scoop.hlsl) computes closest points on a finite 3 mm wide trapezoidal rail. In scoop-local coordinates its upper normal is proportional to (0, 1, 0.28125). This accounts for the 36 mm drop over 128 mm. The rail has sharp collision edges. Small decorative fillets and curved rear corners in the mesh remain approximations.

Gravity first advances the sphere. On an established upper contact with a stationary scoop, static friction can cancel this tick’s tangential displacement as well as the velocity. Both tests must fit the existing friction budget. Secondary projections only correct geometry. The support term is limited by one gravity step, the predicted downward travel and the remaining downward displacement after solving overlap. This allows legitimate upward motion from other grains or the moving scoop.

[EXAMM - 3](../../Approaches/06-EXAMM-3/Graph.hlsl) uses analytic gravity and learned pair forces. The graph also estimates vertical load support when a lower neighbour overlaps. Subtracting the no-neighbour readout removes the isolated bias. The support can slow net downward acceleration to zero, never reverse it. This empirical term models unresolved support in a dense pile. It cannot supply lateral acceleration. The previous trained weights were retained.

## Verification

The tests read back actual D3D11 particle positions and velocities on an RTX 5070 Ti. They use the same packaged kernels as the simulator. The isolated probes include the archived TRACE as an unchanged control. Pass criteria apply to the four revised scenes.

- The [single-grain sweep](Fixed/one.csv) starts one grain on the rim at each of five pitches. All four held at the normal release angle and slipped off at +0.21 rad. A level-rail control also checks longitudinal creep.
- [Two touching spheres](Fixed/pair.csv) started at rest on the central crossbar, with the lower sphere asleep. Both the wall and center cases measured zero upward displacement in the first tick in all four scenes. Previously the upper sphere rose by about 34–41 µm.
- The [height sweep](Fixed/height.csv) tests seven sizes, nine horizontal positions and six heights from 4 to 150 mm. All 378 EXAMM - 3 cases gave (0, −9.803709, 0) m/s². The expected effective acceleration includes one tick of drag after 9.80665 m/s² gravity. No neighbouring contacts or tool impulses act in this test.
- The CPU graph replay matched the compiled GPU integration over eight frames with 1,638 directed contacts, 1,236 retained and zero allocation overflows. The maximum EXAMM - 3 component error in acceleration was below 0.00008 m/s². The reference uses the unchanged weights and original recorded input frames.

### Full-bed test

Each of the four DLLs started from the same 1,850,398-grain bed. The 12-slat scoop performed a straight stroke and held at 126 mm, pitch −0.11 rad. The first 0.5 s of the hold was excluded. Measurements use world height change over the next 2.5 s for grain IDs meeting the rim location filter at all 51 samples. Counts vary between GPU runs. Results cover the [first three solvers](Fixed/legacy.csv) and [EXAMM - 3](Fixed/graph.csv).

| Scene | Continuous rim tracks | Largest absolute net height change |
| --- | ---: | ---: |
| Grain | 137 | 0 mm |
| EXAMM | 133 | 0.000030 mm |
| EXAMM - 2 | 130 | 0.000120 mm |
| EXAMM - 3 | 155 | 0 mm |

The original climb of roughly 1 mm per hold did not recur. Real shifts are still possible on the vertical inner faces. Three of the 38 inner-face tracks rose by more than 0.25 mm under load. The largest rise was 0.4251 mm.

### Cost and trade-offs

One pass each of the straight, turning and reverse Auto strokes used the same benchmark and initial bed as the [earlier release](../../Approaches/05-TRACE/Benchmark/README.md). This is a limited synthetic comparison. Rendering is excluded. Pickup counts include particles in flight. The visible scoop contents are not calibrated against measured litter.

| EXAMM - 3 metric | Earlier | Revised |
| --- | ---: | ---: |
| Mean GPU ms per eight-tick frame | 22.48 | 27.62 |
| Mean number of grains above 75 mm at lift | 12,707 | 6,993 |
| Mean dig p99 overlap | 234 µm | 264 µm |
| Mean end p99 overlap | 134 µm | 220 µm |
| Mean one-second hold RMS displacement | 0.359 mm | 0.263 mm |

The first experiment that removed all learned load support averaged 59.31 ms per frame and 859 µm dig p99 overlap. The bounded response reduced that compression while keeping free fall vertical. The revised solver still exceeds a 16.67 ms frame budget. [Run totals](Fixed/summary.csv), [averages](Fixed/comparison.csv), [overlap scans](Fixed/geometry.csv) and [capture digests](Fixed/captures.csv) record the final run.

## Reproduction

Run from the Sift root in PowerShell using LLVM-MinGW and a D3D11 GPU. The default regression runs the small controls. Add `-Loaded` to load the full beds. The script writes to a fresh folder in Checks. To test the Windows build assets supply `-Assets ./Play/Sift_Data/StreamingAssets/Approaches`.

```powershell
./Research/ScoopWalls/Regression.ps1 -Compiler clang++.exe -Loaded
./Tools/Build-Graph.ps1 -Compiler clang++.exe -ExammOnly -Check
```

Use the [benchmark instructions](../../Approaches/05-TRACE/Benchmark/Methods.md) with the final arm argument `examm3-half` for the three timed runs. The paired fixture for the revised build is in 06-EXAMM-3/Parity. No model training is needed for the D3D11 checks.
