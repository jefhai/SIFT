# FUN / Poop Patrol

Select **Poop Patrol** in SIFT or press **F10**. Click a clump, coin, fish or watch. The guided scoop slides underneath the selected item and lifts it. **Space** shakes litter through the slats. Repeat if desired. Click the orange bin for a clump or the teal tray for a treasure. **Enter** chooses the appropriate destination automatically. The player can also queue the destination during the lift. **P** pauses, **R** resets, **Home** recenters the camera and **Esc** returns to the scene menu.

A round ends after four clumps and three treasures. Each clump earns 100 points and each treasure earns 150. Every deposit also earns a conservation bonus of `round(120 / (1 + gramsLost / 45))`. Sending loose litter to either destination counts as loss. The holding meter is an asynchronous estimate. Final scoring uses the individual radii and the original material density for every grain transferred.

## Physics scope

The scoop path is assisted. The unchanged GPU kernels resolve the moving slats and all retained grains. A separate read-only GPU survey samples connected layers in 5 × 5 × 4 mm cells. Each object rests on multiple samples from its footprint. This reduces sensitivity to holes or individual grains flying past, while letting the surface fall when excavated. The objects do not push back on the litter. The deck must pass below the selected object's centre before pickup. During transport the scoop guides the load.

Each watch strap has four rigid 9 mm links joined at shared pins. The root pins follow the dial lugs. Gravity, angular limits, damping and contact with the bed, scoop and dish determine link motion. This is a separate position-based hinge solver. The trained models are unchanged.

The trash can and display tray are beyond the bounds of the original GPU solver. The scene transfers grains only after the basket has risen clear of the bed. From that point a separate visual pass carries, slides and scatters the transferred grains. This keeps the grain count and mass accounting exact. Motion outside the bed is an approximation and should not be used as benchmark data.

## Native transfer

`Cleanup.dll` opens the archived `02-Grain` directory, including its full
1,850,398-grain `Bed.bin`, `Predict.cso` and `Solve.cso`. The wrapper includes
the original Grain host and limits both dispatch sizes and the particle count
constant to the remaining prefix. The shader count guard handles the final
partial workgroup. No model files are modified.

## Scene interface

Use the standard C ABI `Open`, `Queue`, `Callback`, `Error` and `Destroy`.
Keep the display buffer at its original capacity. Both `Queue` and `Extract`
return a packet to submit once via the render callback. Each packet retains its
own reference to the world until execution.

1. Call `Queue(scene, &pose, 0)` to publish the initial bed. Ordinary steps
   use a valid scoop pose and 1–16 ticks at 480 Hz.
2. Finish sifting and hold the basket above the tray. Submit
   `Extract(scene, &pose)` with the current pose. Pause additional submissions.
3. Poll `int Active(scene)` until the transfer completes. A result of −1
   means pending. A result of −2 indicates failure and requires reloading.
   The difference between the previous and current counts is the cargo count.
4. Call `int Collected(scene, Grain* dest, int capacity)` with enough space
   for that many records. This copies the last load as scoop-local float4
   coordinates and radii, in metres. It returns the copied count, or −1 for
   a pending or failed operation or an invalid destination. An empty load
   returns 0. Each record's mass in kilograms is
   `1600 × (4π / 3) × radius³`, using the Grain density convention.
5. Update the rendered count and submit `Queue(scene, &parked, 0)` together
   with the external load. The display buffer remains unchanged until this
   step. The inactive suffix then contains zero-radius records. A parked pose
   with y above 0.45 m suppresses interpolation across the tray.

The transfer uses a geometric mask on grain centres in the tilted basket frame.
Its extents in millimetres are x from −56 to 56, y from −3 to 59, and z from
−67 to 68. This is a handoff at the end of sifting. Triggering it inside the
bed would remove intersecting grains as well. Motion after transfer is handled
by the scene. The GPU solver continues stepping the retained grains.

The transfer reads positions, velocities and wake flags back once. It compacts
survivors in order, preserves their velocities and sleep clocks, and wakes
immediate neighbours of the departing basket. The next simulation step rebuilds
spatial links from the reduced prefix. The readback can introduce a short pause
on the render thread. The native solver needs no per-frame readback. The separate support survey reads a small summary asynchronously.

## Build and check

Run `python build.py --compiler <path-to-llvm-mingw-clang++.exe> --check` on
Windows with a D3D11 device. The test exercises the DLL on the full archived
bed. It checks an empty transfer, two successive scoop loads, the unchanged
display during handoff, local coordinates, exact radius and count preservation,
inactive lanes, pending event lifetime and a fresh reload. The precise loads can
vary slightly between executions because GPU contact traversal order can vary.

To run the full player check from the project root after building SIFT, use

~~~powershell
.\Play\Sift.exe -force-d3d11 -sift-cleanup-check "$PWD\Checks\Cleanup" -logFile "$PWD\cleanup.log"
~~~

This checks matched-duration held and shaken loads from the same fresh bed, the scoring difference, invalid destinations, item support, strap articulation, pin separation, grain accounting, reset, a full round and return to the menu. Search the log for `SIFT CLEANUP CHECK PASSED`. Append `-sift-cleanup-smoke` for a shorter clump and watch check.
