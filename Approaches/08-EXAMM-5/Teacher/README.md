# EXAMM - 5 teacher and fixed GRUs

[Training code](Fit.py) · [Checkpoint scores](training.json) · [Teacher weights](Teacher.pt) · [Training targets](targets.npz) · [Held-out comparison](../Evolution/Results/heldout.csv)

All four GRUs see the same 11 transformed inputs and two bounded correction targets as EXAMM. The [sequence index](../Evolution/Winners/sequences.csv) identifies 503 training episodes with 2,057 intervals and 307 validation episodes with 1,028 intervals. A case enters exactly one split. The teacher sees no test rows before its checkpoint and training targets are frozen.

The teacher has two GRU layers of width 32, a linear readout and a tanh on each correction. It has 10,722 parameters. Train it for 32 epochs with seed 5039, AdamW at 0.006, a gradient norm limit of 2 and batches of 80 complete sequences. Padding is excluded from loss. Every sequence has equal weight in the selection MSE. Validation selected epoch 28.

The fixed GRU comparison uses one layer of width two, 96 parameters and two recurrent floats. It trains for eight epochs with AdamW at 0.045. The three paired seeds 5021, 6451 and 8933 selected epochs 8, 7 and 8. These models share the maximum recurrent storage of the deployed EXAMM network. They use a different parameter count and optimizer and have no evolutionary search cost.

## Distillation

The NPZ contains `keys` and `targets` only. Each training key includes the case folder, episode ordinal, pair ID and step. The search checks every key before mixing the two correction targets with weights 0.70 DEM and 0.30 teacher. These are in-sample predictions. Validation and test targets remain unblended. [Reproduction commands](../Evolution/README.md) include the CPU-only training invocation.

Across 2,258 held-out intervals, the teacher reached 1,224.98 nN·s mean vector impulse error. The three small fixed GRUs averaged 1,227.02. The analytical control reached 1,246.46. The teacher inherits the same restrictions on zero normal response and friction as the students. This limits what distillation can correct in a loaded contact network.
