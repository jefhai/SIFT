# Developing Sift

The packaged player needs no editor or compiler. Development used Unity 6000.5.6f1, the built-in render pipeline, Mono x64 and LLVM-MinGW clang++ 23 with the MinGW-w64 Windows headers. Unity presents the tray, UI and camera. The four C++ DLLs own the litter algorithms, so the project does not create millions of Unity rigid bodies.

## Build

Use a Windows x64 MinGW-w64 C++17 compiler and Direct3D 11 hardware. From the project root in PowerShell, run the following commands. You may pass an absolute compiler path to -Compiler.

```powershell
./Tools/Build-Native.ps1 -Compiler clang++.exe -Check
clang++.exe -std=c++17 -O3 -static Approaches/01-Talus/tests/test.cpp -o Temp/TalusTest.exe
./Temp/TalusTest.exe
```

Use -Repack to regenerate the initial 29,606,368-byte particle file. Without it, the tool reuses the existing bed. The native build writes the scene payloads to Assets/StreamingAssets/Approaches. Close any running editor Play session or player that has loaded the files you plan to replace. A loaded Windows module can remain locked until its host process exits.

To rebuild only EXAMM and compare native policies while keeping both prior scene binaries intact, run `./Tools/Build-EXAMM.ps1 -Compiler clang++.exe -Check`. The script takes a snapshot of the existing Grain bed and compiles the five kernels plus the EXAMM DLL. The [EXAMM notes](../Approaches/03-EXAMM/README.md) cover the model, training tools and test conditions.

Open the root folder with Unity, open Assets/Scenes/Lab.unity and press Play. Use **Sift → Build Windows** to rebuild the player. For a batch build, with the editor closed, run the following in PowerShell.

```powershell
$editor = 'C:\Program Files\Unity\Hub\Editor\6000.5.6f1\Editor\Unity.exe'
$project = (Get-Location).Path
& $editor -batchmode -nographics -quit -projectPath $project -executeMethod Assemble.Build -logFile "$project/build.log"
```

## Verify

To build only the latest native scene, use `./Tools/Build-EXAMM2.ps1 -Compiler clang++.exe -Check`. Its tests check the frozen network on D3D11 and run both DLLs in one process. Run `./Approaches/04-EXAMM-2/Smoke.ps1 -Stroke -AlsoLegacy` for the scripted lift and hold. Rebuild the Unity player after changing any DLL or compute shader.

The following mode captures the 3D camera directly, drives the basket, reads back positions and checks the grain mass. It visits EXAMM, Grain, Talus and EXAMM - 2 via the main menu in one player, resets each and reloads both EXAMM scenes. It checks that the model receives observations, activates extra passes, drops no samples and starts with fresh history after reload. EXAMM - 2 must also retain contact state during the stroke. It exits automatically after a successful cycle. The in-game HUD is separate from these camera captures. The test runs eight solver steps per frame to make the trajectory repeatable.

```powershell
$project = (Get-Location).Path
& ./Play/Sift.exe -force-d3d11 -sift-check "$project/Checks" -logFile "$project/check.log"
```

Look for **SIFT | PASS repeated scene load** in the log. The native checks exercise the physics separately. For interactive verification, open Settings, move the slat slider, use Done and try digging. Confirm that right drag or the arrow keys orbit around a stationary tray and Esc returns to the scene list.

## Preserve each iteration

1. Keep EXAMM model and controller revisions in the EXAMM approach. Store each model's measurements under Research/EXAMM-pilot. For a distinct new solver, create a separate numbered source folder under Approaches with its own README, cited data, tests and limitations. Give the DLL and scene a new basename. Preserve existing exports and frozen scene data.
2. Keep the [shared ABI](../Approaches/Shared.h) in metres and radians. Talus uses Create, Step, Read, Mass and Destroy. Grain uses Open, Queue, Callback, Error and Destroy. EXAMM adds Status to the GPU ABI. A new ABI requires an additional host adapter.
3. Add the build to [Build-Native.ps1](../Tools/Build-Native.ps1) and output into its own numbered folder in Assets/StreamingAssets/Approaches. Register its path and ABI in [ScenePhysics.cs](../Assets/Scripts/ScenePhysics.cs), add the scene to [Assemble.cs](../Assets/Editor/Assemble.cs) and add its choice to the [menu](../Assets/Scripts/Interface.cs). Run Sift → Prepare scenes and save the new scene before building.
4. Verify each released approach still loads, responds to input and can return to the menu. The player retains loaded code for pending GPU callbacks and frees the per-scene simulation on exit. Changing scene creates a new simulation. This is a compiled scene list, with no arbitrary DLL discovery or live replacement of a loaded binary.
