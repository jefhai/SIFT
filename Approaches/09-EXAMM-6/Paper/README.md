# EXAMM - 6 on the TRACE Sand tests

This benchmark runs a frozen prediction executable on the same public Sand test trajectories used in [TRACE v2](https://arxiv.org/html/2609.02991v2). Each prediction is scored against the original material point method (MPM) simulation. The comparator reads published TRACE results. It does not execute TRACE weights, benchmark Unity, or run the 1,850,398-grain scene.

[Open the results](../Results/Sand/Report.html) · [Analysis and limits](../Results/README.md)

The CPU [PaperSim.cpp](../PaperSim.cpp) backend transfers the frozen EXAMM surface response to a different particle integrator. Its gravity, friction, contact law and mapping of MPM samples to particles are modeling choices. The dataset provides positions only. An agreement in trajectory error cannot establish correct contact forces or realistic litter behavior.

## Reproduce

Run these PowerShell commands from the project root with Python 3.10+ and NumPy. The tests run offline after downloading the two public test splits. Skip the download block if the files already exist. The uncompressed test objects total about 4.31 GB. Use a directory outside the tracked approach for the data and results.

```powershell
$paper = 'Approaches/09-EXAMM-6/Paper'
$data = 'Checks/Examm6/paper-input'
$root = 'https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets'
New-Item -ItemType Directory -Force -Path $data
foreach ($name in 'Sand','Sand-3D') {
    curl.exe -fL --retry 3 "$root/$name/test.tfrecord" -o "$data/$name.tfrecord"
    curl.exe -fL --retry 3 "$root/$name/metadata.json" -o "$data/$name.json"
}
```

Use [BuildPaper.ps1](../BuildPaper.ps1) with LLVM MinGW on the path. If the source tree sits under a staging directory named `Sift`, use `Sift/Approaches/09-EXAMM-6/Paper` for `$paper`. Every output folder must be new. The default of one worker minimizes load. Set `--workers N` to run independent trajectories concurrently, allowing roughly 250 MB per worker on large 3D cases.

```powershell
$bin = 'Checks/Examm6/paper-bin'
$runs = 'Checks/Examm6/frozen'
& "$paper/../BuildPaper.ps1" -Build $bin
python -B "$paper/test_paper.py" --data $data
python -B "$paper/evaluate.py" --exe "$bin/Paper.exe" --data $data --dim 2 --out "$runs/2d"
python -B "$paper/evaluate.py" --exe "$bin/Paper.exe" --data $data --dim 2 --short --out "$runs/2d-short"
python -B "$paper/evaluate.py" --exe "$bin/Paper.exe" --data $data --dim 3 --out "$runs/3d"
python -B "$paper/compare.py" "$runs/2d" "$runs/2d-short" "$runs/3d" --out "$runs/comparison.json"
```

Use `Control.exe` in separate folders to measure the effect of replacing the learned response with unit gains. For a smoke test add `--limit 1` to the evaluator. The comparator refuses partial test results. Running `test_paper.py` alone exercises synthetic fixtures without needing any downloads.

## Reproduce the full comparison

Use the same data directory as above. The [runner](../RunSand.ps1) checks both complete objects, builds both CPU backends and their controls, then runs them on the same scenes. The optional GPU step requires Windows with Direct3D 11 hardware. It runs serially. The optional HTML input enables per-scene comparisons to the printed appendix rows. Neither an API key nor a training repository is needed.

```powershell
curl.exe -fL https://arxiv.org/html/2609.02991v2 -o "$data/trace-v2.html"
& "$paper/../RunSand.ps1" -Data $data -Output Checks/SandReproduction -Article "$data/trace-v2.html" -Workers 4 -GPU
```

For the separate training sensitivity experiment, download only the prefixes specified below. The settings for the test runs use 25 microsteps to approximate the inferred reference clock, regardless of whether fewer microsteps fit a particular training prefix better. The [material estimates](../Data/Calibration/Material.md) use training data. No material constant is a published measurement of cat litter.

```powershell
curl.exe -fL --range 0-16777215 "$root/Sand/train.tfrecord" -o "$data/Sand-train-part.tfrecord"
curl.exe -fL --range 0-167772159 "$root/Sand-3D/train.tfrecord" -o "$data/Sand-3D-train-part.tfrecord"
python -B "$paper/../Calibrate.py" --data $data --exe Checks/SandReproduction/bin/Continuum.exe --out Checks/material.csv --workers 4
```

## What the second backend changes

The first particle approximation missed the target. We retained its results. The second experiment follows the [original data generator's material-point approach](https://arxiv.org/abs/2002.09405). This makes the comparison exploratory. The initial test scores were already known when this experiment was designed.

[Continuum.cpp](../Continuum.cpp) initializes equal masses with two position frames, a half-interval gravity adjustment to the estimated velocity and zero initial stress and wall memory. Each recorded step uses 25 microsteps. A quadratic B-spline stencil transfers mass and affine momentum to the grid. Gravity and wall constraints act there. Gathering velocities back updates the positions and deformation. A fourth-order log and exponential approximation near the identity estimates elastic strain and applies a frictional Drucker–Prager yield projection. This approximation has no general stability guarantee at large strain. The solver clips positions to the domain and rejects invalid velocities.

The same 63 frozen weights see a scaled relative velocity and a reference radius of 1 mm. This is a transfer experiment. Boundary nodes have zero gap, stationary faces, no adjacent slot and no supplied pressure. Local grid mass substitutes for packing. Half-precision state follows each active face at a grid node. The learned normal gain modulates the 0.035 restitution term after canceling incoming velocity. Slip is damped by the tangential gain up to the Coulomb bound. The matched control sets both gains to one. Neither variant learns the internal material law. The assumption that a moving-grain network transfers to grid nodes is directly tested by the control.

[SandGPU.cpp](../SandGPU.cpp) and [Sand.hlsl](../Sand.hlsl) implement the same calculation with parallel lists and grid gathers. Three warm-up steps precede a full reset. One D3D timestamp span per rollout includes all grid and point updates and writes to the output buffer. Readback, startup, data parsing, graph measurements and scoring are outside that span. Each short window starts a new process. [gpu.py](gpu.py) records one complete hardware sweep and verifies hashes. Atomic insertion order permits small numerical differences. A separate unit-gain kernel can be built with `BuildSandGPU.ps1 -Control` in a fresh folder. Reported controls use CPU execution.

[neighbours.py](neighbours.py) counts unordered point pairs at separation below 0.025, with no self-edges or wall nodes. This is a diagnostic graph constructed after simulation. It is separate from the grid used to advance the points. The five sample steps are 0, 75, 150, 225 and 300. Only the final sample is directly compared to Figure 13. [paired.py](paired.py) checks the count of every trajectory against the appendix, and resamples entire matched scenes 20,000 times. Reported intervals describe sensitivity to the scenes for a frozen model. They exclude training-seed uncertainty.

## Data and model inputs

[DeepMind's GNS release](https://github.com/google-deepmind/deepmind-research/tree/master/learning_to_simulate) supplies the MPM positions. [TRACE Appendix A](https://arxiv.org/html/2609.02991v2#A1) and the [authors' split manifest](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/master/docs/DATASETS.md) describe the tests. The URLs above use the actual public bucket name and case.

| Property | 2D-Sand | 3D-Sand |
| --- | ---: | ---: |
| Official train / validation / test scenes | 1000 / 30 / 30 | 1000 / 100 / 100 |
| TRACE pretraining / tuning / validation subset sizes | 512 / 256 / 16 | 128 / 64 / 16 |
| Test particle IDs summed across scenes | 38,104 | 996,690 |
| Stored states per scene | 321 | 351 |
| Bounds on each axis | [0.1, 0.9] | [0.2, 0.8] |
| Assigned particle radius | 0.0036 | 0.0068 |
| TRACE graph cutoff | 0.015 | 0.025 |

Both tasks use a 0.0025 second step in a closed box. The assigned radii describe TRACE's graph construction. The original MPM samples have no supplied physical radius. Gravity magnitude is not specified by the downloaded metadata. The benchmark never fits any parameter from the held-out positions. Keep model selection and fitting on training and validation data. A transfer model has a different training history from the published networks.

[records.py](records.py) reads only the required TFRecord SequenceExample fields. It checks the full object SHA-256 including CRC bytes against the retrieved public files, validates dimensions, bounds, time step, stored frame counts and particle type, and decodes position data as little-endian float32. An independent SHA-256 over the comma-separated counts for each ordered test split checks agreement with the published appendix scene order. Each worker holds one scene at a time.

Following [sand_data.py](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/master/common/sand_data.py#L47-L69), the reader subtracts the lower bound from each position without dividing by box width. The public model treats a recorded step as one tick and uses position differences for velocity. A physical integrator can divide by 0.0025 to express the same velocity per second. Training-time acceleration normalization has no role in scoring the positions.

## Rollouts and binary format

The harness calls `Paper.exe seed.bin pred.bin HORIZON` in a fresh process for each independent rollout. Seed files begin with two little-endian uint32 values for particle count N and dimension d, followed by C-order float32 positions of shape `[2, N, d]`. The output contains only little-endian float32 positions of shape `[HORIZON + 1, N, d]`. The first output state must match the second input state exactly. Preserve particle order.

- **Long** — The initial pair is frames 0 and 1. Predict frames 2 through 301 without further reference data. The returned sequence includes frame 1 for alignment, as in [the authors' rollout implementation](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/master/common/render.py#L35-L54). The 300 predicted transitions span 0.75 s.
- **Short** — In 2D only, reinitialize positions, velocities and recurrent state at every 20-step window for 15 windows. The successive seeds are frames (0, 1), (20, 21), …, (280, 281). The final predicted frame is 301. The reported short value averages the 300 predicted errors. The paper leaves inclusion of the zero-error anchor unclear, so the alternative is saved as `short_with_seed`.

## Scores and interpretation

[Section 3.3 of TRACE](https://arxiv.org/html/2609.02991v2#S3.SS3) defines the metrics. [metrics.py](metrics.py) uses dataset position units. Each trajectory has equal weight regardless of particle count.

- **Position** — At each frame sum squared differences over axes, take the mean over corresponding particles, then take the square root. The final value is `final`. The mean across all 301 aligned states is `roll_avg`, matching the [released 2D scorer](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/master/scripts/score_all_2d.py#L30-L48). The 3D comparison uses this same convention. The alternative `roll_future` excludes the initial state. It is 301/300 times the aligned mean up to floating-point rounding.
- **2D deposit** — At frame 301 take the absolute difference in maximum y plus the absolute difference in x span, then divide the sum by 0.8. Table A.4 omits 3D deposit. Table 4 includes it, but the specific 3D horizontal projection could not be verified from the public scoring script. This harness omits that comparison.
- **Kinetic energy** — Use half the sum of squared consecutive position differences across particles and dimensions. Treat each particle as unit mass. Divide both curves by the peak reference energy of that trajectory. The shared time conversion cancels. Compare the median trajectory peak ratio in 3D with Table A.4. A ratio near one alone says little about energy decay. The additional `ke_mae` measures mean absolute deviation along the normalized curves.
- **Uncertainty** — The summary gives population standard deviation and quartiles across trajectories. These describe scene variation. Differences against rounded appendix means are descriptive. They cannot establish statistical superiority across training seeds.

[Published values](published.json) come from [TRACE v2 Tables A.3 and A.4](https://arxiv.org/html/2609.02991v2#A1). The appendix scales RMSE and deposit entries by 10⁻². The kinetic energy ratio has no scale factor. The table below uses the original values after conversion. Table 4 averages across training seeds and gives different results, so it is recorded separately.

| Metric | 2D-Sand | 3D-Sand |
| --- | ---: | ---: |
| Mean rollout RMSE | 0.0933 | 0.0989 |
| Mean final RMSE | 0.1175 | 0.1113 |
| Mean short RMSE | 0.0042 | — |
| Mean deposit error | 0.0785 | — |
| Median kinetic energy peak ratio | — | 0.992 |
| Target for 30% lower mean rollout RMSE | 0.06531 | 0.06923 |

`compare.py` reports percentage error reduction as 100 × (1 − measured / published). Negative values mean larger errors. The target applies independently to each dimension. The comparator flags cases where rounding of the printed mean can change the conclusion. No error reduction percentage is assigned to kinetic energy ratios because their ideal value is one.

## Files and timing

- `trajectories.csv` holds individual errors, counts and process wall time in one-based appendix order.
- `curves.csv` holds means and quartiles at the 300 predicted steps. Time is measured from the second input state. Energy curves are computed only for uninterrupted rollouts.
- `summary.json` records the test object and executable digests, split coverage, protocol, worker count and scene statistics. A failed run may leave partial rows but does not produce a complete summary.
- `comparison.json` contains only accuracy and physical diagnostics against the paper.

[Table 5](https://arxiv.org/html/2609.02991v2) reports 12.01 ms per 2D frame and 107.63 ms per 3D frame for TRACE on one RTX 4090. Here `process_wall_s` includes process startup and file I/O. Concurrent jobs overlap. The batch time also includes reference decoding and scoring. Neither time measures GPU inference. A speed comparison requires both models on the same device, with identical scenes, warmup, synchronization, repeat counts and timing boundaries. The [authors' 2D timing script](https://github.com/Data-Driven-Computational-Geotechnics/TRACE/blob/master/scripts/time_inference.py) provides one protocol for that follow-up.
