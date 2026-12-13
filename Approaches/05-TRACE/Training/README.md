# Training the contact graph

Both deployment networks were trained locally on the CPU. The design follows [Zhou et al., TRACE v2, §§2.1–2.7 and Appendix A](https://arxiv.org/html/2609.02991v2). The compact version uses **4 latent channels, 4 memory values and 2 propagation rounds**. [Rollout.py](Rollout.py) also checks a GRU at the paper's 128 / 16 / 8 dimensions. That larger network has 1,081,080 trainable parameters and passed a 32-frame forward test with 4,000 edge observations, including 167 recontacts. Its weights are untrained.

## Measured results

Four unseen 80-grain pours each supply 32 transitions. Acceleration errors are per Cartesian component. Position RMSE uses the 3D distance of each grain from its reference position, averaged in squared units over all grains, sequences and indicated frames before taking the square root.

| Model | Trained parameters | Validation epoch | Acceleration RMSE, m/s² | MAE, m/s² | Rollout RMSE, mm | Final RMSE, mm |
|---|---:|---:|---:|---:|---:|---:|
| Gravity and geometric constraints | 0 | — | 14.383 | — | 2.075 | 2.880 |
| TRACE with GRU | 840 | 23 | 12.193 | 5.827 | 0.594 | 0.859 |
| EXAMM - 3 | 726 | 22 | 12.035 | 5.778 | 0.586 | 0.871 |

The two networks trade places on the final-position metric. Reinitializing every edge at every step raises MAE to 6.032 and 5.848 m/s² respectively, while RMSE changes to 12.211 and 12.017. The evidence for an advantage from retaining memory is mixed. The test set contains 16,648 edge observations, 15,407 carried from the previous frame and 361 newly formed after a prior disappearance. [Training and ablation results](metrics.json) · [Rollouts by seed](rollout.json)

## Data and learning

[Generate.cpp](Generate.cpp) advances the [analytical spinning-sphere DEM](../../04-EXAMM-2/Dense3D/Reference.md) in 2 µs increments, including the moving floor. It records positions, velocities and radii interpolated at 480 or 960 Hz. Each pack gets a random horizontal orientation and origin. For zero-based pack i the seed is 88001 + 271i. Packs 0–15 train, 16–19 select the checkpoint and 20–23 test. These tiny boxes use synthetic material assumptions. They do not validate a full tray, real litter or the paper's material point simulations.

[Train.py](Train.py) fits the networks to velocity differences divided by the sampling interval. Neither receives force labels, angular velocity, the floor schedule or the timestep as an input. The loss is Huber error scaled by each training acceleration component's standard deviation. AdamW uses a cosine schedule from 0.006 toward 0.0005 over 24 epochs, four pours per batch and eight steps per gradient update. Recurrent state carries through all 32 frames with gradients detached at window boundaries. Selection minimizes validation acceleration RMSE. This compact experiment omits training noise.

- **Graph and encoding, equations 1–10.** Pair i < j is active below 1.04 times the sum of radii. The sorted ID dictionary recovers persistent memory. New and returning edges receive learned initialization from raw relative kinematics. The node type is zero for all mobile grains. The encoders use two linear layers with SiLU and an intermediate LayerNorm.
- **Memory and propagation, equations 11–20.** Each endpoint pools incident edge values by learned query and key softmax. Their average and the edge embedding feed a GRU or the [EXAMM adapter](Examm.py). The latter maps eight inputs to six varying features of the frozen [genome 947](../../04-EXAMM-2/Genome.hlsl). Five delayed input features stay constant. Three evolved recurrent outputs carry through time. A fourth output enriches the current message. This reuses an earlier evolutionary search. Only the adapter and graph modules train here. Both variants reuse the updated memory in two independent message and residual RMSNorm blocks.
- **Decoding, equations 21–26.** The node readout predicts external acceleration including gravity. The edge readout uses a positive softplus normal magnitude, a tangent vector and a friction coefficient of 0.1 + 0.9 sigmoid(logit). Forces are scaled by 45 µN. The [runtime graph](../Graph.hlsl) projects shear onto the tangent plane, limits its magnitude to μFn and applies opposite signs to the two grains.
- **Rollout, equations 27–28.** Starting from the first sample, the CPU rebuilds the graph from its own predictions, uses semi-implicit Euler, applies a simultaneous half-overlap correction and projects onto the known box boundaries. A complete rollout spans 33.3 or 66.7 ms. Each check verifies finite outputs, the friction cone and internal force balance.

The optional second stage uses two drift steps and four position-supervised steps. Four epochs increased test rollout errors to 0.613 mm for GRU and 0.592 mm for EXAMM - 3. Its checkpoints stay separate. The simulator uses the acceleration-trained models.

## Reproduce on Windows

Use LLVM-MinGW, Python 3.12, NumPy 2.3.5 and CPU PyTorch 2.15.0. From this folder choose a fresh output location. The optional run writes to that location. Rollout diagnostics read the packaged [weights](weights.json) and validate them against [metrics](metrics.json).

```powershell
$run = '../../../Checks/TRACE-Training'
New-Item -ItemType Directory -Force -Path '../../../Checks' | Out-Null
clang++.exe -std=c++17 -O3 -Wall -Wextra -static Generate.cpp -o '../../../Checks/TRACE-Generate.exe'
& '../../../Checks/TRACE-Generate.exe' $run
python Train.py $run
python Export.py $run --output $run
python Rollout.py $run --latent 128 --memory 16 --rounds 8 --fine-tune 4
```

[Export.py](Export.py) writes both shader branches, numerical vectors and JSON weights. Without `--output` it refreshes the files beside the script. A second run from freshly generated packs reproduced [Networks.hlsl](Networks.hlsl), both parity vectors, weights and training metrics byte for byte on this machine. The [D3D11 comparison](../Parity/Results.txt) passed 2,880 scalar checks. That verifies individual graph functions. Runtime neighbour discovery, integration and memory allocation require separate tests.

The [Examm.py](Examm.py) SHA-256 was `8cf30b71efc8798b97d58ede62e6ae81ab31f28e4650c6130759c316f1d6e0aa`. The input pack digest appears in [metrics.json](metrics.json). Shader and weight digests accompany the parity results.
