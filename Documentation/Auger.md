# Auger · EXAMM‑16 through EXAMM‑20

Select **Auger** under **FUN** in the desktop menu (F12) or in the local web build. The screw starts at 150 RPM with a 120,000-grain load. The initial mound is concentrated at the lower intake. The upper opening overhangs the basin so a discharged grain can fall and roll on the floor. Once the material around the intake runs low, flow can become intermittent or stop. Refill to repeat the experiment.

## Material profiles

EXAMM‑17 is the default in Auger only. Use the model list to select EXAMM‑16, [EXAMM‑18](../Approaches/21-EXAMM-18/README.md), [EXAMM‑19](../Approaches/22-EXAMM-19/README.md) or [EXAMM‑20](../Approaches/23-EXAMM-20/README.md). EXAMM‑20 uses the same material controls and a 131-parameter recurrent cell. It runs at 840 Hz for the first 250 ms after refill and 420 Hz thereafter. EXAMM‑18 shares the material controls and 1,200 Hz clock with EXAMM‑17. It uses a smaller learned cell and six contact iterations. Changing model, count, mix or the rubber mat resets the load. Material edits and speed changes take effect on the next simulation step.

Open **Materials**. Choose **Grain to grain**, **Basin**, **Pipe**, **Blade + shaft**, **Floor** or **Rubber mat**. Each profile describes a contact pair. Set static and sliding friction, rolling resistance, coefficient of restitution and stiffness. A restitution target of 0 suppresses the initial rebound. A target of 1 requests an elastic normal impact. Friction, neighbouring grains and small-impact damping still affect the trajectory. Stiffness is an input to the learned recovery response. It does not specify a calibrated physical spring.

For a simple comparison leave the default mix and RPM unchanged. Watch where grains land, disable the rubber mat, then repeat over the same simulated time. A rough, low-rebound mat tends to collect grains around the outlet. A bare floor can scatter them far beyond the basin. To study the initial bed, set the throttle to zero and refill. See the [matched cone and discharge tests](../Approaches/20-EXAMM-17/README.md).

## Controls

- Set speed from 0 to 240 RPM. At zero the rotor stops and loose grains continue to settle. Pause freezes the whole simulation.
- Choose 25,000, 60,000, 120,000, 180,000 or 300,000 grains. Choosing a different count immediately replaces both the basin load and spilled grains.
- Open **Grain mix** and drag the five bars for 1.6, 2.0, 2.4, 2.8 and 3.2 mm diameters. Each number previews the quantity in that bin. Relative amounts are normalized to the selected total. Leave one bar above zero. **Apply & refill** starts the new load.
- For EXAMM‑16 open **Friction** to adjust static and sliding friction, the solid-surface multiplier and rolling resistance live. Static friction constrains the sliding range to 35–100% of its value.
- On desktop use the right mouse button to orbit, the wheel to zoom, Space to pause, R to refill and Escape to close a panel or return to the menu. The web build supports touch and free camera.

## Model

The pipe and flight follow the DiscRoom manufacturing assets in `Visuals/ResinConveyor.cs` and `Visuals/FeedAuger.cs`. The lining adapts the PlasticDust shader and uses a 64 × 144 contact map. The clear polymer adapts the CoffeeCarafeGlass look to SIFT lighting. Only the straight pickup assembly is used. Rotation and collision share the same phase, 106 mm pitch, 6 mm shaft radius and 2.3 mm flight thickness. Outer and inner pipe radii are 38.10 and 33.02 mm. The blade radius was increased from 30.50 to 31.92 mm to reduce radial clearance from 2.52 to 1.10 mm. The original clearance allowed a pure 1.6 mm load to fall back past the flight. The bottom 10 mm of the 530 mm screw is exposed. The 360 × 250 mm basin has a 116 mm rim and rounded corners.

EXAMM‑17 uses a trained recurrent cell for individual contact responses and a GPU impulse solver for their simultaneous effects. The [shared compute kernel](../Assets/Resources/Auger17.compute) builds the neighbourhood, maintains keyed contact history and integrates position and spin. The mat is a rounded 420 × 380 × 4 mm pad. The solver uses the nearest solid and a bounded set of grain contacts per grain. The selected model applies only to the auger.

### Legacy EXAMM‑16

This is a hybrid contact experiment. The [EXAMM‑16 friction network](../Approaches/19-EXAMM-16/README.md) runs at 400 Hz on the closest supported contact and updates tangential speed, spin and four recurrent values. The network has no auger-specific retraining. The normal contact solver in [Auger.compute](../Assets/Resources/Auger.compute) integrates gravity, queries neighboring spheres, resolves the rounded basin, open tube, shaft and moving helicoid, and handles the floor at 1,200 Hz. It does not reuse the EXAMM‑13 scoop motion head. No virtual belt moves grains up the pipe. All output grains retain their original IDs and radii.

Seeding uses matching deterministic HCP lattice positions in Unity and the browser. Changing the mix or count resets angular and recurrent state, coating and phase. Each frame advances at most 30 contact steps. At sustained frame rates below 40 FPS, simulation time therefore advances slower than real time. Contact and GPU scheduling can diverge between platforms. The model can scatter grains widely after landing. The experiment does not establish calibrated physical throughput.

## Checks

Build the Unity player with `Assemble.Build` and run `Play/Sift.exe -force-d3d11 -sift-auger-check <output-directory>`. The check follows IDs from inside the upper pipe through the open end and down to the floor, then stops the rotor and refills with a single size. An earlier EXAMM‑16 run observed 3,885 grains through the lip and 3,488 landed at 4.5 simulated seconds.

The EXAMM‑16 browser kernel is generated from the same desktop kernel and the trained weights using `Tools/WebGPU/auger.py`. The browser check covers motor off, the default load and both diameter extremes. The criteria are finite positions, unchanged radii, no floor leakage at sampled frames, zero discharge with the rotor stopped and positive discharge under power. These checks measure function and conservation of the particle inventory. They do not measure predictive accuracy against physical experiments.
