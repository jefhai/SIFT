using System;
using System.Runtime.InteropServices;
using UnityEngine;

/// <summary>Poll from the Unity main thread. Delta is in degrees, once per rendered frame.</summary>
public sealed class GyroInput : IDisposable
{
    public bool Available { get { Poll(); return source != null; } }
    public string Source { get { Poll(); return source ?? "No gyro"; } }

    string source;
    bool disposed;
    int frame = -1;
    Gyroscope device;
    bool enabledDevice;
    Vector2 delta, bias, weightedRate;
    float calibrationTime, quietTime;

    public Vector2 Delta()
    {
        Poll();
        return delta;
    }

    // This calibrates angular rate. The orbit controller owns the absolute viewpoint.
    public void Recenter()
    {
        bias = weightedRate = delta = Vector2.zero;
        calibrationTime = 0.5f;
        quietTime = 0f;
    }

    void Poll()
    {
        if (disposed || frame == Time.frameCount) return;
        frame = Time.frameCount;
        delta = Vector2.zero;
        float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);
        Vector2 rate;
        if (!Read(out rate, ref dt) || !Application.isFocused || dt <= 0f) return;
        // Reject NaNs, infinities and impossible spikes before they reach the camera.
        if (!(rate.sqrMagnitude < 3600f * 3600f)) return;

        if (calibrationTime > 0f)
        {
            calibrationTime -= dt;
            if (rate.sqrMagnitude < 3f * 3f)
            {
                weightedRate += rate * dt;
                quietTime += dt;
            }
            if (calibrationTime <= 0f && quietTime >= 0.2f)
                bias = weightedRate / quietTime;
            return;
        }
        rate -= bias;
        if (rate.sqrMagnitude > 0.45f * 0.45f) delta = rate * dt;
    }

    bool Read(out Vector2 rate, ref float dt)
    {
        rate = Vector2.zero;
#if UNITY_EDITOR_WIN || UNITY_STANDALONE_WIN
        if (controller != IntPtr.Zero || (!unavailable && Time.realtimeSinceStartup >= retryAt))
        {
            try
            {
                if (ReadController(out rate, ref dt)) return true;
            }
            catch (Exception e) when (e is DllNotFoundException || e is BadImageFormatException ||
                                      e is EntryPointNotFoundException)
            {
                StopController();
                unavailable = true;
            }
        }
#endif
        if (device == null)
        {
            if (!SystemInfo.supportsGyroscope) return false;
            device = Input.gyro;
            enabledDevice = !device.enabled;
            if (enabledDevice) device.enabled = true;
        }
        if (source == null)
        {
            source = "Device gyro";
            Recenter();
        }
        Vector3 v = device.rotationRateUnbiased;
        rate = new Vector2(-v.y, v.x) * Mathf.Rad2Deg;
        return true;
    }

#if UNITY_EDITOR_WIN || UNITY_STANDALONE_WIN
    const uint GameControllers = 0x2000;
    const int Gyro = 2;
    IntPtr controller;
    bool initialized, unavailable;
    float retryAt;
    ulong lastTime;

    bool ReadController(out Vector2 rate, ref float dt)
    {
        rate = Vector2.zero;
        if (!initialized)
        {
            SDL_SetMainReady();
            bool ownEvents = SDL_WasInit(0x200 | GameControllers) == 0;
            if (SDL_InitSubSystem(GameControllers) != 0)
            {
                retryAt = Time.realtimeSinceStartup + 5f;
                return false;
            }
            initialized = true;
            // We poll directly, so never accumulate an unread queue of IMU events.
            if (ownEvents)
            {
                SDL_JoystickEventState(0);
                SDL_GameControllerEventState(0);
            }
        }

        SDL_GameControllerUpdate();
        if (controller == IntPtr.Zero)
        {
            retryAt = Time.realtimeSinceStartup + 1f;
            int count = SDL_NumJoysticks();
            for (int i = 0; i < count; ++i)
            {
                if (SDL_IsGameController(i) == 0) continue;
                IntPtr pad = SDL_GameControllerOpen(i);
                if (pad == IntPtr.Zero) continue;
                try
                {
                    if (SDL_GameControllerHasSensor(pad, Gyro) == 0 ||
                        SDL_GameControllerSetSensorEnabled(pad, Gyro, 1) != 0) continue;
                    controller = pad;
                    source = "Gamepad gyro";
                    lastTime = 0;
                    Recenter();
                    break;
                }
                finally
                {
                    if (controller != pad) SDL_GameControllerClose(pad);
                }
            }
            if (controller == IntPtr.Zero) return false;
        }
        if (SDL_GameControllerGetAttached(controller) == 0 ||
            SDL_GameControllerGetSensorDataWithTimestamp(controller, Gyro, out ulong stamp, out Sample v, 3) != 0)
        {
            ClosePad();
            return false;
        }
        // SDL timestamps are microseconds. A driver with no timestamps returns 0.
        if (stamp != 0 && lastTime != 0 && stamp >= lastTime)
            dt = Mathf.Min((stamp - lastTime) * 0.000001f, 0.05f);
        lastTime = stamp;
        rate = new Vector2(-v.y, v.x) * Mathf.Rad2Deg;
        return true;
    }

    void ClosePad()
    {
        if (controller == IntPtr.Zero) return;
        SDL_GameControllerClose(controller);
        controller = IntPtr.Zero;
        source = null;
    }

    void StopController()
    {
        ClosePad();
        if (initialized) SDL_QuitSubSystem(GameControllers);
        initialized = false;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct Sample { public float x, y, z; }

    const CallingConvention C = CallingConvention.Cdecl;
    const string Lib = "SDL2";
    [DllImport(Lib, CallingConvention=C)] static extern void SDL_SetMainReady();
    [DllImport(Lib, CallingConvention=C)] static extern uint SDL_WasInit(uint flags);
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_InitSubSystem(uint flags);
    [DllImport(Lib, CallingConvention=C)] static extern void SDL_QuitSubSystem(uint flags);
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_JoystickEventState(int state);
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_GameControllerEventState(int state);
    [DllImport(Lib, CallingConvention=C)] static extern void SDL_GameControllerUpdate();
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_NumJoysticks();
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_IsGameController(int index);
    [DllImport(Lib, CallingConvention=C)] static extern IntPtr SDL_GameControllerOpen(int index);
    [DllImport(Lib, CallingConvention=C)] static extern void SDL_GameControllerClose(IntPtr pad);
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_GameControllerGetAttached(IntPtr pad);
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_GameControllerHasSensor(IntPtr pad, int type);
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_GameControllerSetSensorEnabled(IntPtr pad, int type, int enabled);
    [DllImport(Lib, CallingConvention=C)] static extern int SDL_GameControllerGetSensorDataWithTimestamp(
        IntPtr pad, int type, out ulong timestamp, out Sample values, int length);
#endif

    public void Dispose()
    {
        if (disposed) return;
        disposed = true;
#if UNITY_EDITOR_WIN || UNITY_STANDALONE_WIN
        StopController();
#endif
        if (device != null && enabledDevice) device.enabled = false;
        source = null;
        delta = Vector2.zero;
    }
}
