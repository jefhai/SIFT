# Frozen contact kernel timings

[Runner](Run.ps1) · [D3D11 host and CPU comparison](Hardware.cpp) · [Kernel](Contact.hlsl) · [Frozen weights](../Winners)

This is a post-selection experiment. It reads the original weights and shader digests from the six winning EXAMM - 5 folders and checks them before every run. The candidate tables, training targets, checkpoints, deployment choice and validation scores remain unchanged.

## Measurements on the RTX 5070 Ti

[All candidates](results/summary.csv) · [Samples](results/samples.csv) · [Adapter](results/adapter.txt)

The selected Blend-5021 model took a median 6.469 µs for 131,072 inference slots. The original bounded decoder with that model took 7.590 µs, versus 6.300 µs with unit gains. Inference alone ranged from 4.859 to 6.469 µs across the six winners. The selected model was the slowest of those six on this workload. These results make a case for including measured latency in a fresh search.

All 13 profiles passed the CPU comparison. The streaming test returned 813.48 GB/s effective throughput. The bounded test uses the original training decoder. The [runtime changes](../../Results/README.md) constrain normal rebound in dense beds. The complete simulation also pays for the grid, neighbour history and scoop substeps.

## Reproduce

From the Sift project root, run the first command with LLVM-MinGW clang++ on PATH for CPU replay and offline shader compilation. No graphics device is created in this mode. Run the second only when the graphics card is available. Give each measurement a new results folder.

```powershell
$runner = './Approaches/08-EXAMM-5/Evolution/Hardware/Run.ps1'
& $runner -Build ./Checks/Hardware5 -Compiler clang++.exe
& $runner -Build ./Checks/Hardware5 -Reuse -Hardware -Results ./Checks/Hardware5-run1
```

The hardware run requires D3D11. It uses the default hardware adapter and records its name in `adapter.txt`. Rebuild without `-Reuse` after changing the harness or the models.

## What is measured

Pack the 888 complete withheld contact histories, totaling 2,258 pair intervals, into 64 lanes. Assign each history to the shortest lane and repeat that lane from its first observation until 64 intervals have been reached. This gives 4,096 observations for parity, including repeated rows. Every history starts from zero memory. These are prescribed inputs, independent of previous predictions.

Each dispatch runs 131,072 contact slots. Slots share the 64 lanes of inputs but hold their own recurrent history. Dispatch order rotates by 257 positions each interval. The median, minimum and maximum GPU times in `summary.csv` come from D3D11 timestamps across batches of 64 dependent dispatches. Divide elapsed time by 64 to obtain microseconds per dispatch. Discard one warm-up batch, retain up to nine samples, discard disjoint timestamps and require at least five valid samples. The underlying times are in `samples.csv`.

- **Inference** evaluates the selected shader function, including input transformation, hidden-state reads and writes and gain output. Each slot reserves two float32 values, including single-state winners. The second result pair is zero. The uniform output record is 16 bytes.
- **Bounded** evaluates the same function with two packed half-precision state lanes and computes the capped normal impulse and friction-limited tangent magnitude from both projected spring components. Compare this with the **Analytical** row, which applies the identical decoder with unit gains and no neural state. The two profiles use different state layouts. Treat each comparison separately.
- **Effective copy bandwidth** comes from an independent GPU streaming test alternating two 128 MiB buffers. The kernel reads a uint4, increments its lanes and writes a uint4. The timing includes the integer operations. Count 256 MiB per dispatch, calculate decimal GB/s and take the median after warm-up. This is measured effective transfer throughput. Physical DRAM transactions and the actual bandwidth consumed by the contact kernel require hardware counters. Shared observations can be served by cache.

After GPU timing, read the 4,096 lane results and compare both gain values and two impulse magnitudes to CPU float arithmetic from the exported shader equations. CPU packed mode converts the two carried values through binary16 every step. Fail on nonfinite outputs, absolute gain error at least 0.0001 for float memory or 0.003 for half memory, or absolute impulse error at least 10⁻⁷ N·s. The [separate audit](../Results/parity.json) checks the deployed shader arithmetic against the archived double-precision genome.

The measured interval excludes compilation, initial transfer, readback, contact detection, neighbour lookup, memory allocation, trajectory integration, scoop handling and rendering. The full-bed comparison against TRACE remains a [separate benchmark](../../Check/README.md).
