# Indirect motion through grain contacts

**A paired test isolates the role of grain-to-grain forces in this CPU model.** We found 435 grain IDs that received a relayed disturbance and never touched the moving divider, even when pair forces were disabled. Their mean response fell from 2.755 mm to exactly zero after disabling those forces. Floor contact and gravity remained active. The experiment uses fresh synthetic piles outside the training, validation and test splits.

![Mean horizontal response over four pulse steps with matched pair-force control](Relay.svg)

## Protocol

[Transfer.cpp](Transfer.cpp) reuses the double-precision [offline DEM contact law](../../../Data/Generate.cpp). It runs no trained network or scene DLL. Each of six independent seeds creates 144 spheres of radius 0.88–0.96 mm in a 5.96 mm wide lane. Each side of a 3 mm vertical divider has eleven close columns of six grains and a detached six-grain column 90 mm from the origin. The pile has an open top and open ends. The floor and sides have friction 0.53, the divider 0.38 and grain pairs 0.56.

After 0.10 s of settling, each branch clones the exact state, including spin and tangential contact history. The divider either stays still, travels to +9 mm or travels to −9 mm. Each pulse moves at 0.27 m/s, giving offsets of 2.25, 4.50, 6.75 and 9.00 mm in four 120 Hz steps. This matches the opening pulse of the [GPU test](../../Transmission.cpp). The shared response statistic is half the positive branch displacement minus half the negative branch displacement. Gravity and any identical motion in both branches cancel.

Each microstep records the contact force vector from the divider and from every interacting pair. The stationary branch supplies the force baseline at the same instant. A contact qualifies when its force changes by more than 10⁻¹² N, including appearance or separation. A chain starts at a changed divider contact. A subsequent grain contact can extend it only when the sender was reached at a **strictly earlier** microstep. We store one first-arrival path per grain and pulse sign. The threshold detects small disturbances. It does not measure transport speed or the share of motion due to a particular path.

| Classification over the full pulse | IDs | Step 1 | Step 2 | Step 3 | Step 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct force from the divider in any branch | 78 | 1.029 | 2.205 | 3.363 | 4.522 |
| Relayed through grains only | 714 | 0.417 | 1.365 | 2.295 | 3.150 |
| Unreached | 72 | 0.000 | 0.000 | 0.000 | 0.000 |

Values are mean responses in mm, pooling 864 IDs over six piles at 224 microsteps per observation. Seed means for the relayed group ranged from 2.961 to 3.326 mm at step four. Repeating from the same prepared states with 448 microsteps changed the pooled relayed mean to 3.147 mm. The six piles are the independent replicates. Grains in one pile interact.

One example in [events.csv](events.csv) is seed 301019, grain 62, negative pulse at 224 microsteps. Its recorded path starts at divider contact on grain 5 at tick zero. It reaches grain 62 via grain 65 at tick 151 after 17 pair links. Its signed response at step four is 1.185 mm. Following the `minus_from` links reconstructs the recorded sequence. A predecessor of −1 denotes the divider and −2 indicates no recorded path.

## Intervention and limits

The second set of branches suppresses all grain-pair forces **after** settling. Grains can now pass through each other. Consequently 279 of the 714 previously relayed IDs now touch the divider. The paired comparison in the chart excludes these 279 and uses exactly the same 435 remaining IDs in both conditions. Removing contact forces changes packing and support, so this is a mechanism test. It cannot calibrate the response of a scoop, prove transmission in the GPU model or establish real-material accuracy. The narrow lane deliberately encourages relays. The GPU study uses its own geometric screen and lacks this microstep force trace.

## Reproduce

From this folder, build with LLVM MinGW and run the standard-library Python check. [Verify.py](Verify.py) verifies the force threshold, predecessor ordering and hop counts, branch arithmetic, starting-state identity between resolutions and the negative control. It writes [per-seed results](summary.csv) and the chart.

```powershell
clang++ -std=c++20 -O3 -march=native -ffp-contract=off -static Transfer.cpp -o Transfer.exe
.\Transfer.exe events.csv
python Verify.py
```
