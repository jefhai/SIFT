# EXAMM‑14 · Extended Sand study

This is the 96-hour follow-up to the [readout fit](../README.md). The budget counts active elapsed training time shared between 2D and 3D. Windows sleep, restarts and the final evaluation can extend the finish time. The run does not replace the interactive scene or publish partially fitted weights.

## Run and recover

Use Windows with a D3D11 GPU, LLVM-MinGW, PowerShell, Python 3.11+ and NumPy. Prepare the [prefix files](../../Data/README.md) and [test inputs](../../../16-EXAMM-13/Table5/README.md#reproduce) in separate directories. Provide a new working directory on a volume with roughly 40 GB available. The public training files download in verified ranges, with a 32 GB compressed cache cap and an 8 GB free space reserve for cache writes.

~~~powershell
./Start.ps1 -Work E:/SIFT-Training/EXAMM14-96h -Data D:/Sand14 -Test D:/TestBins
~~~

Open `Dashboard/Training.html` inside the working directory. It reads local scripts and images without a server. The page can be closed without interrupting training. The trainer requests that Windows stay awake while connected to AC power. This request ends with the process. No startup entry is created.

To pause the trainer after a generation, create an empty `PAUSE` file in the work directory. The independent downloader can continue. After a reboot or pause, run `./Start.ps1 -Work . -Resume` from the work directory. The launcher checks stored process IDs. Keep the original source inputs, the Python installation and the work folder available. Machine-specific paths live in Local.json outside the repository.

## Experiment

- [Data.py](Data.py) checks the existing 48 2D and 20 3D training scenes, then extends both caches to 1,000 each as data arrive. The sampler prioritizes newly available scenes before replenishing shuffled pools. The 12 and 6 validation scenes stay fixed. No test trajectories are loaded for fitness.
- [Train.py](Train.py) starts each dimension from its selected EXAMM‑14 checkpoint. [The GPU runner](Runner.cpp) accepts all 252 graph parameters, including the delayed edges, and the existing readout and exchange count. The topology stays fixed. The search alternates dimensions and cycles through four populations in each one. Each generation compares ten candidates on the same six training scenes for 300 predictions each. The best two survive. Transfers across populations use training scores.
- Each winner is evaluated on every validation scene in its dimension. Selection minimizes the [initial score](../Fit.py) plus 0.13 times the excess of relative overlap above 0.01. Training and validation sample overlap every 60 steps. The two selected models run on the 30 and 100 original test scenes only after training, measuring overlap every step. GPU cost contributes to fitness, so other activity on the workstation can change the rankings.
- The [CPU image worker](Images.py) exports a reference and prediction comparison for validation scene 1 of every generation using recorded forecast outputs. It keeps the last eight replay clips per dimension, the initial checkpoint and milestone clips. PNG sheets remain available by generation. 3D displays 1,900 evenly spaced IDs. The optimizer scores every point. Recording and rendering occur outside GPU timing, but consume CPU and storage.
- `Run/Latest.json` stores resumable population state. The 1-, 6-, 24- and 96-hour checkpoints include both populations and selected genomes. The binary weights archive holds a row of 285 little-endian float32 values per generation, including the exchange count. Detailed logs and all data caches remain outside Git.

The [TRACE study](https://arxiv.org/html/2609.02991v2#A1.T2) trained separate models. A four-day single-GPU budget does not reproduce its hardware, training algorithm or workload. Report test results separately from dashboard validation.
