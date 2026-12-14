# EXAMM‑15 · Replacing TRACE’s edge GRU

[Measured results](Results/comparison.csv) · [Readout diagnostic](Results/diagnostic.json) · [Reproduce the study](Reproduce.md) · [Search implementation](Search/README.md)

**Question** — Can an evolved recurrent cell carry contact history more accurately or cheaply while the released TRACE graph and physics decoder stay fixed?

**Pilot finding** — TRACE had the lowest position error on both pilot scenes. The compact cell used less memory and ran faster in the isolated CPU test. The full-width cell reduced 3D error relative to the compact version, but its error remained 32.5% higher than TRACE’s. The models here are offline research checkpoints for the authors’ Sand simulator. SIFT’s interactive TRACE scene and historical EXAMM scenes are unchanged.

## What changes inside TRACE

~~~mermaid
flowchart LR
    A[Recorded or predicted positions] --> B[TRACE contact graph]
    B --> C[Edge encoder and spatial attention]
    C -->|128 edge + 128 context| D{One memory update}
    D --> E[Original GRU]
    D --> F[EXAMM recurrent cell]
    E --> G[16 memory values]
    F --> G
    G --> H[Frozen message passing and force decoder]
    H --> I[Original integration and projection]
~~~

Each comparison uses exactly one of the two branches. [Edge.py](Edge.py) replaces the GRU inside a copy of the authors’ spatiotemporal memory module. It adapts the storage format at birth and readout. The remaining learned weights, graph builder, ID matching, learned birth function, endpoint attention, eight processor rounds, force and node decoders, integration, overlap projection and box constraints are shared. This is an intervention in the [released source and checkpoints](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/tree/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a). The stored graph can diverge during prediction because positions diverge.

The [TRACE paper](https://arxiv.org/html/2609.02991v2) describes the Sand records as position trajectories. They contain no per-pair force, contact label or recurrent state. The [authors’ layer](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/trace/tracegnn/layers.py) consumes the encoded edge and spatial context. One-dimensional here means a sequence over time for a single unordered pair. Keeping vector inputs preserves direction and the influence of surrounding grains.

## Pilot results

Each row measures the mean over predicted frames of the square root of mean squared Euclidean position error across particles. Lower is better. Both variants start from the same two MPM positions. Each forecast then uses its own predictions. The known seed contributes no samples to this table.

| Validation scene | Particles | Steps | TRACE GRU | EXAMM distilled | EXAMM motion-tuned | EXAMM full width | TRACE reset |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2D · 8 | 273 | 64 | **0.00680** | [0.01599](Results/Distilled/D2/metrics.json) | [0.03244](Results/Motion/D2/metrics.json) | [0.01917](Results/Full/D2/metrics.json) | 0.01618 |
| 3D · 5 | 7,244 | 32 | **0.01407** | [0.02953](Results/Distilled/D3/metrics.json) | [0.02143](Results/Motion/D3/metrics.json) | [0.01865](Results/Full/D3/metrics.json) | 0.01419 |

The compact 3D search selected its seed graph. It offers no evidence of an advantage from topology evolution. Of 48 proposals per dimension and width, 29 compact 2D, 11 compact 3D, 27 full-width 2D and 13 full-width 3D passed the structural limits. The archived candidate tables record every score.

These are short development checks on one validation scene per dimension. They cannot establish a general performance gain, a Table 5 speedup, GPU throughput, full-bed behaviour or a 30% improvement. The official test split was untouched. The full-width experiment followed inspection of the compact results and reused these validation cases.

### Cost at the cell boundary

| Variant | Stored values per edge | Coefficients including projections | 2D cell time | 3D cell time |
|---|---:|---:|---:|---:|
| Released GRU | 16 | 13,152 | 1.285 ms | 1.284 ms |
| Distilled | 10 / 9 | 3,575 / 3,574 | 1.194 ms | 1.125 ms |
| Motion-tuned | 10 / 9 | 3,575 / 3,574 | 1.196 ms | 1.129 ms |
| Full width | 19 | 4,206 / 4,204 | 1.419 ms | 1.445 ms |

Paired values give 2D then 3D. The GRU row uses the distilled comparison. The [raw table](Results/comparison.csv) includes matched GRU times for each run.

The timing uses the median of 22 alternating calls after five warmups on 8,192 recorded edge inputs with two CPU threads. It includes the student’s projection, recurrent update and readout. It excludes birth, attention, graph construction and decoding. Microbenchmarks use ready states and synthetic delayed-state initialization. They describe this implementation on this machine. Full forecast wall times in the raw files vary with the number of active contacts and cannot isolate GRU replacement cost.

## How the experiment works

1. [Pairs.py](Pairs.py) reconstructs persistent neighbourhood edges from MPM positions and finite differences using the released radius and strict neighbourhood rule. Each track starts at the initial graph or a genuine new edge and survives 32 consecutive frames. Particle IDs define continuity. Histories end on a gap. Short-lived edges remain underrepresented.
2. [Sequences.py](Sequences.py) extracts the original 128-value edge encoding and 128-value incident-edge attention context. The released GRU supplies the 16 memory targets. Each dimension uses 512 fit, 256 selection and 256 audit histories, half from later births. Combined across dimensions this gives 65,536 pair updates. See the [2D](Results/index-2.json) and [3D](Results/index-3.json) manifests for disjoint source scenes within each split.
3. [Evolve.py](Evolve.py) fits 12 input directions to training-only teacher gate activations and folds the projection into a single matrix. An affine memory code has 8 or 16 coordinates. The EXAMM core consumes the 12 features and previous code. It retains one to three additional delayed values. After initialization, the student feeds its own predictions back into its sequence.
4. Each search proposes 48 graphs using the [EXACT implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32). Native BPTT uses three iterations on 64 fit histories with teacher feedback and 64 selection histories. For eligible graphs, external selection is 50% full-history memory MSE, 25% first-four MSE and 25% final-eight MSE on all 256 selection tracks, with student feedback. That score enters evolution before island insertion. No scene rollout occurs inside fitness. The selected cell and projections receive 400 additional Adam steps, retaining the best selection checkpoint.
5. [Motion.py](Motion.py) separately refines the compact winner against observed accelerations from MPM. Only student parameters receive updates. Each example replays up to four preceding recorded graphs and decodes one observed frame. The objective combines smooth L1 on normalized accelerations with 0.2 times the memory loss. We used 160 updates in 2D and 16 in 3D. The differing budgets limit cross-dimensional interpretation.
6. [Validate.py](Validate.py) checks withheld histories and asks the same frozen predictor to simulate Sand. The reset forecast reruns the original learned birth function every step. A separate hidden-state control in the JSON supplies a zero previous state after the initial birth. [Check.py](Check.py) verifies unchanged weights, edge identity handling, deterministic samples and attention parity. Peak feature difference on checked frames was zero. The four native winners replayed in float32 within 3 × 10⁻⁷.

## What to investigate next

[Diagnostic.py](Diagnostic.py) gives an oracle the target memory and solves for its best possible code under each fitted affine readout. The eight-value readout alone sets a floor of 43.8% of the compact model’s hidden MSE in 2D and 46.9% in 3D. These percentages concern memory reconstruction only. The full-width models reduce hidden RMSE from 0.178 to 0.146 in 2D and 0.196 to 0.157 in 3D. This helped the 3D forecast and hurt the 2D forecast. Training on accelerations also had opposite effects across dimensions. The proxy alone is insufficient for choosing the best simulator.

Prioritize the effect of memory on decoded motion. Score the same candidate cells on short, teacher-forced examples spanning contact birth, slip, separation and recontact, including edges lasting fewer than 32 frames. Keep the pair-history screen inexpensive and check a shortlist against MPM through the frozen graph. Reserve fresh scenes and full-length forecasts for confirmation. Require matched GPU timings and independent seeds before drawing conclusions about the 30% target.
