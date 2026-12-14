# Cannonball mode in EXAMM - 13

Press **F6** from the SIFT menu. Press **B** or choose **Cannonball** on the toolbar. The scoop disappears from the view, grain shading and contact queries. Use **B** again to restore it over the same litter. Switching tools preserves the grain buffer, learned histories and clock.

![One sphere descending into the tray](Impact.png)

| Control | Action |
|---|---|
| Right drag or arrows | Orbit the full circle from a low view to directly overhead |
| Pointer and left click | Launch toward the selected spot on the initial bed plane |
| Space | Launch toward the centre |
| Hold left mouse or Space | Repeat with unlimited rounds |
| Wheel or Home | Zoom or restore the camera |
| B | Switch tools without refilling |
| P or R | Pause or refill in the current mode |
| Tab or Esc | Show controls or return to the scene menu |

Each click immediately replaces the previous sphere. Holding repeats every 0.52 seconds of simulation time. One 64 mm sphere is visible at a time. There is no launcher mesh or trajectory overlay. The raised rim can intercept shallow paths. The pointer refers to the initial bed plane, so a mound or an existing dent can shift the first contact.

![Two successive impacts with one visible sphere](Bed.png)

## What runs on the GPU

[Input and replay](../../../Assets/Scripts/ImpactMode.cs) · [Native host](../EXAMM13.cpp) · [Interactive bindings](Bindings.h) · [Sphere update](Sphere.hlsl) · [Grain inference](../Contacts.hlsl) · [Surface shading](../../../Assets/Resources/ImpactBall.shader)

The Windows player loads **Impact13.dll** for this scene. Scoop mode dispatches the original five compute kernels. Ball mode keeps the same 1,850,398 IDs and uses the same EXAMM‑13 weights. A sphere supplies signed distance, normal and surface displacement in place of the scoop. Two learned exchange layers evaluate the sphere and then query the tray at the updated position. The original EXAMM13.dll and scoop benchmarks remain separate.

The ball uses an explicit rigid-body update with gravity, rounded tray walls, rim and tabletop contacts. It receives an approximate reaction estimated from the learned surface response before the proposal and during the two exchanges. Accumulation happens on the GPU, using fixed-point sums. One float4 conveys the centre and radius to both the ball renderer and the grain shading pass. The interactive loop needs no CPU readback and uses no Unity rigid bodies.

This is a **hybrid coupling experiment**. The material has a dark iron appearance. The effective density in the response model is 850 kg/m³, comparable to a hollow object. No new impact training was performed. The network was trained on much smaller per-step surface motions. The ball has no angular dynamics. The estimated reaction omits some recurrent contributions and can count the same contact more than once. Exact momentum conservation, physical impact accuracy and rebound height have yet to be established.

## Checks

[Integration test](Check.cpp) · [Native observations](Checks.txt)

On the RTX 5070 Ti the default test made 15 launches across 1,875 network samples, with 29 full-bed inspections in the main run. It verified radii by ID, total mass, finite values, sphere state, clock phase and tool changes. At the 24-tick comparison, zero grains differed from the raised-scoop control by over 1 mm. At tick 270, 83,538 IDs initially within the central 50 mm differed by over 1 mm. Sampled tray intrusions above 1 µm were zero. These checks do not establish continuous collision accuracy.

**Known limitation.** The ball can compress grains against the floor. At tick 150 of the vertical test, 117 grain centres were inside the sphere. The deepest observed surface overlap at that sample was 2.154 mm. One inspection can miss shorter events. The separate Windows replay checks camera-relative launches, a different aim point, low and top-down views, switching back to the scoop and clearing the ball on reset.

From this directory, use the built assets, LLVM-MinGW, PowerShell and a fresh scratch directory.

~~~powershell
$assets = (Resolve-Path '../../../Assets/StreamingAssets/Approaches').Path
$work = (New-Item -ItemType Directory -Force '../../../../Checks/Impact').FullName
clang++ -std=c++20 -O3 -static -municode Check.cpp -ld3d11 -o "$work/Verify.exe"
& "$work/Verify.exe" $assets 12
& ../../../Play/Sift.exe -force-d3d11 -sift-impact "$work/replay" -logFile "$work/replay.log"
~~~

The [interactive build script](../../../Tools/Build-Impact13.ps1) is also invoked by the normal EXAMM‑13 build. The player writes **SIFT | PASS interactive ball** after its checks. The usual **-sift-check** replay still tests every scene in scoop mode.
