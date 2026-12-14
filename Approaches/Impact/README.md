# Sphere interaction for archived GPU solvers

In a simulation press **B** to switch between the scoop and a single reusable sphere. The bed remains in place. The application renders the position returned by the selected solver extension. The scoop is parked outside the interaction region while the sphere is active. On return, the host initializes the preceding and current scoop poses together, avoiding a sweep through the bed.

## Scope

[Interactive.cpp](Interactive.cpp) builds fourteen distinct Windows DLLs for Grain, the local TRACE adaptation and EXAMM versions 1 through 12. Each extension includes the corresponding original C++ host and loads its original compiled grain shaders from that solver's numbered directory. It adds the two exports `AttachBall` and `QueueBall`. Each command retains both the solver and sphere resources until the render thread completes. EXAMM - 10 retains its Hybrid, DEM and MPM model selector. The archived DLLs remain available for their original benchmarks.

This path differs from [EXAMM - 13](../16-EXAMM-13/Impact/README.md), which also passes the sphere geometry into the trained surface network. Talus uses its own CPU implementation.

## What is learned

The existing model controls grain interactions at its original frequency. The new [boundary shader](Sphere.hlsl) adds an explicit rigid contact step between the ball and those grains. No new weights were fitted. These are hybrid interactions. Results here cannot be attributed to the original networks alone or to the authors’ TRACE model.

Every nominal 480 Hz input tick advances the selected solver on its own clock, integrates the sphere, then checks all 1,850,398 grain centres against it. The shader updates the live position and motion buffers before the next solver sample. It sums the approximate reaction on the GPU and publishes one centre and radius. A zero-time tool swap leaves all grain values unchanged. The solver retains the same spatial index, contact history, and sample phase across input packets.

| Host family | Native motion representation | Contact speed limit |
|---|---|---:|
| Grain, TRACE, EXAMM 1–7 | metres per second | 0.68 m/s |
| EXAMM 8–9 | millimetres per 120 Hz update | 0.20 m/s |
| EXAMM 10–12 | millimetres per 400 Hz update | 0.44 m/s |

The limits apply to the motion handed back to the archived grain solver after direct contact. They temper out-of-distribution disturbances. The sphere uses the same effective density and tray dimensions as the EXAMM - 13 experiment. The reaction combines approach velocity and compression with tangential friction. When the sphere presses a grain against the floor, the shader moves the grain to the intersection of both clearance surfaces. Discrete updates, velocity limits and competing wall contacts can still cause residual penetration or imperfect momentum balance. The approximation does not include ball spin, independent material calibration or a reference impact trajectory. Timings from the original scoop studies do not describe this mode.

## Build and check

From the SIFT root, after building the underlying solvers, use PowerShell and LLVM-MinGW.

~~~powershell
& ./Tools/Build-Impact.ps1 -Compiler clang++.exe -Check
~~~

[Compile.cpp](Compile.cpp) embeds the compiled boundary kernels in the extension DLLs. The [integration check](Check.cpp) runs all fourteen scenes, including three configurations of EXAMM - 10. It compares motion against a raised scoop at the same simulated time, checks every ID's radius and mass, switches while paused, launches again at a different point and replaces an existing ball. The report includes the deepest sampled tray penetration and the number of centres inside the sphere at the first impact check. Those diagnostics do not constitute precision or continuous-collision guarantees.

For one solver pass a scene number from 2 to 15 after the asset path.

~~~powershell
& ./Temp/Impact/Verify.exe ./Assets/StreamingAssets/Approaches 6
~~~
## Observed checks on an RTX 5070 Ti

The central impact initially left 173 and 962 grain centres inside the ball in two EXAMM - 10 variants. Projecting onto the floor contact circle removed those intersections at the sampled time. The updated native check requires zero interior centres at this sample. All 16 GPU configurations here passed. Depending on the model, 22,166 to 82,921 grains near the centre moved by over 1 mm compared with the raised-scoop control. EXAMM - 8 had the largest sampled tray penetration at 0.1905 mm. These checks do not exclude partial surface overlap or penetration at other times.

The packaged player’s `-sift-all-impact` check passed 18 configurations including Talus and EXAMM - 13. It checks the initial mode, pause, descent, local bed response, mass, replacement, scoop restoration and unchanged displayed particles on a paused return to the scoop. See [development](../../Documentation/Development.md) for the commands.
