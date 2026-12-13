# Gyroscope orbit

The Windows build can use a motion controller to orbit the tray. Try a DualSense or a Nintendo Switch Pro Controller over a USB data cable. Sift accepts the first controller for which SDL reports and enables a standard gyro. A controller that exposes only sticks and buttons cannot provide motion input. Paired Joy-Con devices with only separate left and right gyro channels are outside this implementation.

Press **G** to toggle gyro orbit. Press **H** with the controller still to recalibrate if the view drifts. **Home** resets the camera. You can also hold the **right mouse button** and drag to orbit, then use the **mouse wheel** to zoom.

## Quick check

1. Connect the controller, focus the SIFT window and enable gyro orbit with **G**. Leave the controller still for half a second during calibration.
2. With the buttons facing up and the triggers pointing away from you, turn the controller to the right. The camera should orbit right. Raise the trigger edge to move the camera higher. Stop moving and check that the view holds steady.
3. Unplug the controller and try right-dragging. Reconnect it and allow a second for detection, then hold it still for calibration.

If SIFT reports **No gyro**, try a direct USB connection. A controller remapper can present a virtual controller with no motion sensor. Bluetooth support varies. Sift leaves [PlayStation extended Bluetooth reports](https://wiki.libsdl.org/SDL2/SDL_HINT_JOYSTICK_HIDAPI_PS5_RUMBLE) at the system default because forcing them can disrupt DirectInput in other applications. SDL includes [PlayStation 5](https://wiki.libsdl.org/SDL2/SDL_HINT_JOYSTICK_HIDAPI_PS5) and [Switch](https://wiki.libsdl.org/SDL2/SDL_HINT_JOYSTICK_HIDAPI_SWITCH) HID drivers. Individual controller and firmware combinations still need a physical test.

## How the camera receives motion

`GyroInput` uses [SDL's controller update](https://wiki.libsdl.org/SDL2/SDL_GameControllerUpdate), checks [sensor availability](https://wiki.libsdl.org/SDL2/SDL_GameControllerHasSensor), [enables reporting](https://wiki.libsdl.org/SDL2/SDL_GameControllerSetSensorEnabled) and reads the [latest timestamped sample](https://wiki.libsdl.org/SDL2/SDL_GameControllerGetSensorDataWithTimestamp). If no controller provides a gyro, it checks the host's [Unity device sensor](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Gyroscope-rotationRateUnbiased.html). Many desktop systems have no such device.

The main thread reads one sample per rendered frame. The [sensor axes](https://github.com/libsdl-org/SDL/blob/release-2.28.2/include/SDL_sensor.h) map to yaw and pitch as `(-Y, X)`. Multiplying radians per second by elapsed seconds and by 180/π gives the angular delta in degrees. Roll is ignored. The integration interval uses the sensor clock where available and otherwise uses unscaled frame time, capped at 50 ms to limit jumps after stalls. A long frame or a quick shake can lose motion. This is relative rate control and can drift.

`Recenter()` samples stationary bias for 0.5 s, ignoring readings above 3°/s. A 0.45°/s dead zone suppresses small residuals. The orbit controller owns the absolute viewing angle. Polling pauses camera movement while the window is unfocused. The controller subsystem is released on disposal.

## Library and verification

The bundled `Assets/Plugins/x86_64/SDL2.dll` is an unmodified Windows x64 build of **SDL 2.28.2** from Blender 5.1's `blender.shared` directory. Blender's `license/license.md` lists SDL under the zlib license. The [SDL notice](../Assets/StreamingAssets/ThirdParty/SDL2.txt) travels with the simulator. The [upstream release](https://github.com/libsdl-org/SDL/tree/release-2.28.2) documents the library source.

SHA-256 of the packaged DLL is `0E2DFEC48DFEE583767074F01FA7A725D11F359BF8DB8872625AA7409383B54B`.

The input class compiled against Unity 6000.5.6f1. A separate smoke test initialized this SDL library, detected no motion controller, and used simulated Unity sensor readings to verify angular conversion, loss of focus, recalibration and cleanup. Hardware motion and reconnection remain unverified.
