# Official TRACE Sand-3D checkpoint on CPU

[Verify.py](Verify.py) runs the authors’ trained 3D weights on a small, prescribed graph. Its independent PyTorch implementation follows the forward pass in the published [model](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/trace/tracegnn/model3d.py#L506-L692) and [layers](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/trace/tracegnn/layers.py#L162-L218). It uses standard PyTorch tensor operations for attention and message aggregation. No code from the external repository was executed. No checkpoint is bundled in Sift.

## What was verified

The [Sand-3D checkpoint](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/checkpoints/sand3d/trace_3d_final.pt) matched the upstream Git blob ID `bc14c04789042498d1bf2d5123a41ff13d6fe537`. The verifier checks the SHA-256 digest before loading. All 167 state tensors matched strictly, including 1,083,000 registered parameters and 30 scalar buffer entries. The architecture uses 128 latent channels, 16 memory values per undirected edge and eight message-passing blocks. The state includes eight additional 128-value normalization scales registered by the authors. Their forward loop uses the normalization inside each block and leaves those additional scales unused.

The fixture starts with 18 particles on a 3 × 3 × 2 lattice. It repeats that observation, moves one corner out of range and then restores the original graph. Each observation is prescribed independently. The four frames are linked only by pair memory. With radius 0.0068 and a neighbour cutoff of 0.025 in the checkpoint's coordinates, active edges include nearby grains without geometric overlap.

| Observation | Active edges | Retained edges |
|---|---:|---:|
| Initial lattice | 73 | 0 |
| Same inputs with history | 73 | 73 |
| One isolated corner | 67 | 67 |
| Corner restored | 73 | 67 |

All six returning pairs matched their fresh-start memory vectors exactly. At identical input, the largest acceleration difference between retained and fresh memory was 0.000115901 in checkpoint units. The absolute value of the summed internal acceleration along each axis stayed below 7.65 × 10⁻¹¹. Reversing edge traversal order changed acceleration components by at most 1.45 × 10⁻⁹. All outputs were finite and each decoded shear magnitude respected its learned friction limit. Two runs on PyTorch 2.15.0+cpu produced identical [JSON reports](result.json).

## Differences from Sift

The official model and Sift's [training implementation](../Training/Train.py) have different tensor shapes and physical conventions. Increasing Sift's hidden sizes alone cannot load this checkpoint.

| Component | Authors’ Sand-3D model | Sift training graph |
|---|---|---|
| Node features | Eleven values including clipped distances to six walls | Eight values including scaled position |
| Inputs and dynamics | Saved feature statistics, displacement per frame, unit masses | Sift coordinate and velocity scales, SI grain masses |
| Memory and propagation | Linear birth output, biased attention projections, separately encoded reverse edges | Activated birth output, bias-free attention projections, shared edge embedding |
| Decoder | Learned acceleration and direct pair outputs in checkpoint units | Sift acceleration and force scales with a tangential-plane projection |

The authors’ [force head](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/trace/tracegnn/layers.py#L404-L422) caps the vector magnitude. The [published forward pass](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/trace/tracegnn/model3d.py#L633-L666) adds that vector directly to the normal force. The verifier preserves this behavior. The nominal shear vector had a measurable normal component in this fixture.

## Reproduce

From this folder, use a current patched CPU PyTorch installation. The following PowerShell example places the weights outside the project.

```powershell
$file = Join-Path $env:TEMP 'trace_3d_final-7c2ec26.pt'
Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/Data-Driven-Computational-Geotechnics/TRACE/7c2ec2618b63f226f17cca9eb27dcb16ec784d0a/checkpoints/sand3d/trace_3d_final.pt' -OutFile $file
python Verify.py $file
```

The expected SHA-256 is `c73675dd43e1627f64c589c0d0b1c61ac85cc89cfeb77c95b43cda2a5e672a57`. Loading uses `torch.load(..., weights_only=True, map_location="cpu")`. The implementation checks tensor compatibility and numerical invariants. It has no paired output from the upstream Python executable for exact numerical comparison. The fixture excludes integration, constraint projection, physical calibration and the [paper's granular-collapse evaluation](https://arxiv.org/html/2609.02991v2). It provides no evidence about throughput or accuracy in a litter bed.
