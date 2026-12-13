# Why the top layer moves

When a slat moves right it can push or drag a grain resting on it. That grain pushes against its neighbours. Some of those neighbours transmit part of the disturbance upward and sideways. The motion of a grain far from the slat depends on its contact history, tangential slip, the surrounding load and whether the chain of contacts breaks. A common direction is expected in a connected pile. Its magnitude, delay and decay with distance are the useful measurements.

## Three different routes to motion

| Solver | How influence moves | What complicates interpretation |
| --- | --- | --- |
| [Grain GPU](../../02-Grain/Contacts.hlsl) | Neighbours exchange normal and friction-limited tangential velocity changes. Position corrections also move grains. A contacting grain can wake nearby sleepers. | Fixed friction, bounded corrections, thresholded wake and sleep and spherical grains can change transfer and damping. |
| [SIFT compact TRACE](../../05-TRACE/README.md) | A pair retains recurrent history by grain ID. Its endpoints pool information about other contacts. Two neural message rounds, a pair force decoder and an external acceleration decoder contribute to motion. | The runtime also applies geometric overlap corrections, velocity limits, quiet support and moving-tool constraints. A visible difference cannot be assigned to the GRU alone. |
| [EXAMM - 9](../Contacts.hlsl) | The recurrent proposal sees neighbouring displacements. Three shared neural message layers exchange signals through the evolving geometry. | Memory belongs to a grain. The node classifiers can stop transmission. A moving surface is itself observable within a gap of 4 mm. |

In [the published TRACE network, sections 2.2–2.6 and Appendix A.1](https://arxiv.org/html/2609.02991v2), each nearby pair has a keyed memory. Attention pools incident contacts, then a GRU updates that pair's memory. Eight message rounds use the updated memories. The decoder applies equal and opposite pair forces with friction constraints and a separate external response. Several rounds can carry information across several neighbours within an update. The number of neural rounds does not specify a physical wave speed. SIFT's compact scene uses different weights, smaller embeddings and fewer rounds.

## What the tests establish

- [Mirrored pulse](Transmission.md) measures the signed response in the same initially interior grains after opposing lateral strokes. Subtracting the two branches and dividing by two cancels motion common to both, including vertical settling to first order. A stationary branch reveals asymmetry. A conservative geometric exclusion reduces direct-tool effects. The count of initial neighbour links describes the initial packing only. The graph can change during the pulse.
- [A separate CPU intervention](Reference/Transfer/README.md) records time-ordered contact-force paths. For 435 relayed grains that never touched the divider with or without pair forces, disabling grain-to-grain forces reduced the mean mirrored response from 2.755 mm to zero. This establishes a mechanism in that DEM model. It supplies no required response magnitude for the full basket.
- [Matched load versus excavation](README.md) distinguishes drainage from pickup. Comparing the same simulation time matters. The [interactive controller](../../../Assets/Scripts/Studio.cs) advances at most ten 480 Hz ticks per displayed frame. A slow solver can therefore look slower or smoother in real time. The native tests prescribe the motion in simulated time.

## Independent reference data

[TRACE, sections 3.1–3.3](https://arxiv.org/html/2609.02991v2) uses material point method trajectories of randomized collapsing sand bodies. The benchmark reserves 30 whole 2D trajectories and 100 whole 3D trajectories for testing, separately from validation. Positions supply the observations. The data do not label pair forces or use a shaking basket. This benchmark measures trajectory prediction, so it cannot certify the accuracy of a scoop's force transfer.

A more useful physical check would reserve an unseen batch of litter, measure its grain size distribution, use a weighed starting load and record synchronized tool and grain tracks in a transparent test cell. Vary the drive frequency, slot width and bed depth independently. Use visible tracers at known depths and record discharged mass versus time. Compare signed horizontal displacement, phase lag, decay with depth, retained mass and their repeatability. Keep complete experimental runs and material batches separate across training, validation and testing. No such physical measurement is included here.
