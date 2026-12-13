# EXAMM with a one-step delay limit

The [first search](../evolution/README.md) produced an accurate history signal but required several lagged features. The second experiment fixed both minimum and maximum explicit delay at one timestep. This restricts skip connections. Memory cells can still retain information indefinitely. All other training settings, inputs and splits remained unchanged.

Three CPU searches evaluated 1,004 insertions each. They took 26–32 seconds. Trial 2's [genome 965](winner.bin) had the lowest validation sum of mean squared errors, 0.0008991532. See the [search log](summary.csv), [input hashes](inputs.csv) and [graph](graph.json). There are 137 parameters, six hidden nodes (one GRU, two delta and three MGU cells), 66 direct edges and 18 delayed edges. No test episodes entered training or candidate ranking. The decision to study shorter delays came after the first study. The second test comparison is exploratory.

The [streaming CPU model](Model.h) exactly reproduced all 1,024 upstream validation and test outputs. Its state occupies 184 bytes in the double-precision reference port. The [GPU implementation](../gpu/README.md) stores only six hidden values plus one past compression input. The other delayed sources are time-invariant or already retained.

On 512 test steps, normal and tangential mean absolute errors were 0.249 and 0.518 mN. The network predicted the direction of the force difference in all 28 matched stationary comparisons. The same network reset at every sample has no way to distinguish the two histories. The raw network exceeded the friction limit on 54 steps. It also added energy in 16 of 128 [free collisions](../rollout/README.md) even after clamping. Current accuracy is insufficient for replacing the interactive contacts.

From this directory, with the [pilot tools built](../../../../Research/EXAMM-pilot/README.md), run the following to reproduce the scores. The scorer accepts overrides for the compiler, build directory and checkout. Use a separate scratch directory for each search.

```powershell
New-Item -ItemType Directory ../short-replay | Out-Null
Copy-Item -LiteralPath winner.bin,inputs.csv,summary.csv -Destination ../short-replay
../evolution/Score.ps1 -Run ../short-replay

node ../evolution/Search.cjs ../short-new ../../../../Research/EXAMM-pilot/build/search.exe --short
../evolution/Score.ps1 -Run ../short-new
```

[Full metrics](report.txt) · [Test predictions](test.csv) · [Paired differences](history.csv)
