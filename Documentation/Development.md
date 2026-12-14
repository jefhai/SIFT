# Developing Sift

The packaged simulator needs no editor or compiler. Development used Unity 6000.5.6f1, the built-in render pipeline, Mono x64 and LLVM-MinGW clang++ 23 with the MinGW-w64 Windows headers. Unity presents the tray, UI and camera. Each of the sixteen C++ DLLs owns its litter algorithm. The Unity host passes a kinematic pose and a rendering buffer. The grain contacts, integration, boundary constraints and sleep decisions all run in the native solvers.

## Build

Use a Windows x64 MinGW-w64 C++17 compiler and Direct3D 11 hardware. From the project root in PowerShell, run the following commands. You may pass an absolute compiler path to -Compiler.

```powershell
./Tools/Build-Native.ps1 -Compiler clang++.exe -Check
clang++.exe -std=c++17 -O3 -static Approaches/01-Talus/tests/test.cpp -o Temp/TalusTest.exe
./Temp/TalusTest.exe
```

Use -Repack to regenerate the initial 29,606,368-byte particle file. Without it, the tool reuses the existing bed. The native build writes the scene payloads to Assets/StreamingAssets/Approaches. Close any running editor Play session or standalone application that has loaded the files you plan to replace. A loaded Windows module can remain locked until its host process exits.

Build the twelfth scene with `./Tools/Build-EXAMM9.ps1 -Compiler clang++.exe`. Its five compute shaders evaluate a recurrent motion network and three tied neural message layers. The build uses the frozen weights. See [training and model selection](../Approaches/12-EXAMM-9/Train/README.md), [software shader checks](../Approaches/12-EXAMM-9/Check/Parity.md) and the [eleven-solver benchmark](Media/AllSolvers/README.md).

Build the thirteenth scene with `./Tools/Build-EXAMM10.ps1 -Compiler clang++.exe`. The build packages the three trained models and a common 400 Hz solver. Use F3 from the main menu and Tab to change the Motion model. A switch recreates the bed. See the [training procedure](../Approaches/13-EXAMM-10/Train/README.md) and [full-bed test protocol](../Approaches/13-EXAMM-10/Check/Methods.md).

Build EXAMM - 11 with `./Tools/Build-EXAMM11.ps1 -Compiler clang++.exe`. Keep the version 10 source directory in place because the version 11 shader includes its evolved DEM core and observation map. Press F4 in the menu. See the [regression tests](../Approaches/14-EXAMM-11/Air/README.md), [timing procedure](../Approaches/14-EXAMM-11/Bench/README.md) and [independent TRACE replays](../Approaches/14-EXAMM-11/Authors/README.md).

Build EXAMM - 12 with `./Tools/Build-EXAMM12.ps1 -Compiler clang++.exe`. Keep versions 10 and 11 in place for the shared observation map and previously trained layers. Press F5 to open version 12. The [training guide](../Approaches/15-EXAMM-12/Train/README.md) covers the recurrent fit, contact replay and GPU counters. The [Sand model](../Approaches/15-EXAMM-12/Sand/README.md) has a separate CPU build and evaluation.

Build [EXAMM - 14](../Approaches/17-EXAMM-14/README.md) with `./Tools/Build-EXAMM14.ps1 -Compiler clang++.exe` after EXAMM - 13. Select F7. The player uses Impact14.dll for both tools. Run the [Sand experiment](../Approaches/17-EXAMM-14/Sand/README.md#reproduce) separately. Open Training.html locally with the adjacent scripts and Previews folder.

Build EXAMM - 13 with `./Tools/Build-EXAMM13.ps1 -Compiler clang++.exe`. Keep versions 10 through 12 for shared inference code and the original Grain bed for initialization. Select F6 from the menu. See [training and measurements](../Approaches/16-EXAMM-13/README.md) for the frozen fit, compared checkpoints and limitations.

The build also runs [Build-Impact13.ps1](../Tools/Build-Impact13.ps1). The player opens Impact13.dll and uses the same five scoop kernels. Its additional GPU path supports the **B** toggle without creating a new grain buffer. Offline benchmarks still load EXAMM13.dll directly. See the [impact checks](../Approaches/16-EXAMM-13/Impact/README.md) for the native and in-player test commands.

The **B** toggle works in every scene. [Build-Native.ps1](../Tools/Build-Native.ps1) builds the [Talus](../Approaches/01-Talus/Impact/README.md) and [GPU](../Approaches/Impact/README.md) interactive DLLs after the original hosts. To rebuild those extensions alone, run `./Tools/Build-TalusImpact.ps1 -Compiler clang++.exe -Check` and `./Tools/Build-Impact.ps1 -Compiler clang++.exe -Check` before rebuilding the player. Keep each extension beside its original assets. Run the player with `-force-d3d11 -sift-all-impact OUTPUT_DIRECTORY -logFile OUTPUT_LOG` to exercise each scene and all three EXAMM - 10 variants. The log ends with `PASS all interactive scenes` on success.

The [Table 5 comparison](../Approaches/16-EXAMM-13/Table5/README.md) builds separate D3D11 executables. Its Sand geometry and timing code are excluded from the player.

Build the eleventh scene with `./Tools/Build-EXAMM8.ps1 -Compiler clang++.exe`. Its two GPU kernels run a learned 120 Hz displacement model with no subsequent contact correction. See [training, validation and shader checks](../Approaches/11-EXAMM-8/README.md) and the [ten-solver timing protocol](Media/Solvers/README.md).

For the tenth scene, run `./Tools/Build-EXAMM7.ps1 -Compiler clang++.exe -Check`. This verifies the frozen model hashes and exercises the five compute kernels with D3D11 WARP. See the [EXAMM - 7 instructions](../Approaches/10-EXAMM-7/README.md) for the GPU and Sand evaluations.

Use `./Tools/Build-EXAMM6.ps1 -Compiler clang++.exe -Check` for the ninth scene. The [Sand comparison](../Approaches/09-EXAMM-6/Paper/README.md) uses separate research executables. It leaves the packaged simulator and the archived TRACE solver intact.

Run `./Tools/Build-EXAMM5.ps1 -Compiler clang++.exe -Check` for EXAMM - 5 alone. This uses D3D11 WARP on the CPU for the small tests. [Full-size offline checks](../Approaches/08-EXAMM-5/README.md) and [dedicated GPU runs](../Approaches/08-EXAMM-5/Check/README.md) are separate. The native solver and frozen contact model are in the 08 folder.

To build EXAMM - 4 alone, run `./Tools/Build-EXAMM4.ps1 -Compiler clang++.exe -Check`. Its frozen student is checked against the checkpoint digest. The full-bed check loads the archived EXAMM - 2 runtime payload and the new payload under Assets. The [training and audit instructions](../Approaches/07-EXAMM-4/Evolution/README.md) are needed only for a new experiment.

To rebuild only EXAMM and compare native policies while keeping both prior scene binaries intact, run `./Tools/Build-EXAMM.ps1 -Compiler clang++.exe -Check`. The script takes a snapshot of the existing Grain bed and compiles the five kernels plus the EXAMM DLL. The [EXAMM notes](../Approaches/03-EXAMM/README.md) cover the model, training tools and test conditions.

Open the root folder with Unity, open Assets/Scenes/Lab.unity and press Play. Use **Sift → Build Windows** to rebuild the simulator. For a batch build, with the editor closed, run the following in PowerShell.

```powershell
$editor = 'C:\Program Files\Unity\Hub\Editor\6000.5.6f1\Editor\Unity.exe'
$project = (Get-Location).Path
& $editor -batchmode -nographics -quit -projectPath $project -executeMethod Assemble.Build -logFile "$project/build.log"
```

## Verify

After the scoop and gravity correction, use `./Tools/Build-Graph.ps1 -Compiler clang++.exe -ExammOnly -Check` to rebuild EXAMM - 3 independently. The graph build script selects each scene's shader and the current paired reference. The archived compiler and reference inside 05-TRACE represent the original comparison. For the [D3D11 scoop and free-fall regression](../Research/ScoopWalls/Regression.md), use `./Research/ScoopWalls/Regression.ps1 -Compiler clang++.exe -Loaded`.

To build only the two graph solvers use `./Tools/Build-Graph.ps1 -Compiler clang++.exe -Check`. This checks both network exports and replays a graph through the compiled runtime kernels. A Python installation is only needed for [retraining](../Approaches/05-TRACE/Training/README.md) or regenerating the fixtures. The [full benchmark](../Approaches/05-TRACE/Benchmark/Methods.md) uses the Windows DLLs without Unity.

To build only EXAMM - 2, use `./Tools/Build-EXAMM2.ps1 -Compiler clang++.exe -Check`. Its tests check the frozen network on D3D11 and run both older EXAMM DLLs in one process. Run `./Approaches/04-EXAMM-2/Smoke.ps1 -Stroke -AlsoLegacy` for the scripted lift and hold. Rebuild SIFT in Unity after changing any DLL or compute shader.

The following mode captures the 3D camera directly, drives the basket, reads back positions and checks the grain mass. It visits all sixteen scenes via the main menu, resets each and reloads the fourteen recurrent scenes. It checks controller activity, substeps or extra passes, retained contacts where available, sample loss and fresh state on reload. It exits automatically after a successful cycle. The on-screen telemetry is separate from these camera captures. The test runs eight nominal 480 Hz ticks per frame. EXAMM - 8 and EXAMM - 9 each consume those ticks in two learned intervals. Versions 10 through 13 carry the fractional interval forward, completing 6, 7 and 7 learned updates every three frames.

```powershell
$project = (Get-Location).Path
& ./Play/Sift.exe -force-d3d11 -sift-check "$project/Checks" -logFile "$project/check.log"
```

Look for **SIFT | PASS repeated scene load** in the log. The native checks exercise the physics separately. For interactive verification, open Settings, move the slat slider, use Done and try digging. Confirm that right drag or the arrow keys orbit around a stationary tray and Esc returns to the scene list.

## Preserve each iteration

1. Keep EXAMM model and controller revisions in the EXAMM approach. Store each model's measurements under Research/EXAMM-pilot. For a distinct new solver, create a separate numbered source folder under Approaches with its own README, cited data, tests and limitations. Give the DLL and scene a new basename. Preserve existing exports and frozen scene data.
2. Keep the [shared ABI](../Approaches/Shared.h) in metres and radians. Talus uses Create, Step, Read, Mass and Destroy. Grain uses Open, Queue, Callback, Error and Destroy. EXAMM adds Status to the GPU ABI. A new ABI requires an additional host adapter.
3. Add the build to [Build-Native.ps1](../Tools/Build-Native.ps1) and output into its own numbered folder in Assets/StreamingAssets/Approaches. Register its path and ABI in [ScenePhysics.cs](../Assets/Scripts/ScenePhysics.cs), add the scene to [Assemble.cs](../Assets/Editor/Assemble.cs) and add its choice to the [menu](../Assets/Scripts/Interface.cs). Run Sift → Prepare scenes and save the new scene before building.
4. Verify each released approach still loads, responds to input and can return to the menu. The runtime retains loaded code for pending GPU callbacks and frees the per-scene simulation on exit. Changing scene creates a new simulation. This is a compiled scene list, with no arbitrary DLL discovery or live replacement of a loaded binary.
