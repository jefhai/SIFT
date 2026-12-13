# EXAMM - 10 training and deployment

[Independent DEM generator](../Data/README.md) · [Sand training windows](../MPM/README.md) · [Topology search](../Evolution/README.md) · [Edge learning](../Results/edge.md) · [Offline DEM tests](DEM-test.md) · [Shader verification](../Check/Parity.md)

## Controlled training budget

DEM, MPM and Hybrid start from three independently evolved recurrent graphs. Every search uses 2,000 proposals. The three decoders see the same number of 32-step windows over 14 epochs, with 72 batches of 1,536 windows per epoch. Samples are drawn with replacement. Hybrid draws exactly half of every batch from each training stream. [Fit.py](Fit.py) samples 8,192 fixed validation windows per arm and chooses by mean step error, RMS step error and endpoint drift. Scores across different validation mixtures are not directly comparable. Compare all three on a common evaluation instead.

[Model.py](Model.py) fine-tunes only the enabled recurrent connections, their biases and the shared decoder. The graph maps 20 scalar observations to eight outputs with up to four lagged values per grain. [Features.h](../Features.h) also supplies eight vectors. A feed-forward network with widths 29, 28, 16 and 10 consumes the transformed inputs, recurrent outputs and inverse length scale. Its outputs control movement, mix the two learned motion estimates and weight the eight vectors. The two internal layers use SiLU.

- **Coherent motion.** A small linear network maps prior displacement and an oriented length-scale feature to displacement. Its two coefficients come from 16 iterations of robust regression on coherent training rows. Both are estimated before decoder fitting and frozen. There is no supplied gravitational acceleration or fixed persistence coefficient at inference.
- **Local interactions.** The nonlinear decoder weights prior motion, average neighbour motion, orientation, two direction summaries, surface normal, surface motion and the direction of moving neighbours. A sigmoid output blends this estimate with the linear estimate. A separate logit selects zero or nonzero motion.
- **Exchanges.** Two tied layers rebuild local graphs from proposed positions and evaluate radial neural messages. [Edges.py](Edges.py) trains pair strength, density attenuation and surface response. The Hybrid export specializes its edges by coordinate convention. That gives it more stored parameters than either pure arm. All three arms use synthetic support-plane augmentations to train containment, including the MPM arm. The arm names refer to the trajectory stream.
- **Indirect motion.** The search favours initially slow grains that respond along the mean movement of neighbours without a moving nearest wall. During decoder fitting, a broader proxy gives fourfold weight to receivers starting below 0.025 encoded units per step, with a neighbour mean above 0.025, a target above 0.012, a positive dot product with that mean and zero nearest-surface travel. The objective also includes endpoint drift over a window, step error, a squared-speed proxy and activity classification. These proxy labels cannot identify a unique causal contact chain. Separate paired interventions measure held-out transfer.

### What is evaluated

The [Sand study](../Paper/README.md) uses the frozen fitted motion model, its original activity prefilter and both exchanges, compiled as C++ with the Sand length scale. [The 100 small DEM scenes](DEM-test.md) use the fitted motion model and both exchanges without a coarse prefilter. **The released full-bed DLL has a different input gate and output activation.** The original [Contacts.hlsl](../Contacts.hlsl) is retained as the full-bed pilot. The compiled [BedContacts.hlsl](../BedContacts.hlsl) uses [Bed.py](Bed.py) calibration for the large resting bed. Changing the full-bed head after the failed pilots did not change either offline score.

The first full-bed stroke demonstrated unstable collective motion in all three arms. A hybrid grain reached 914 mm on the lift snapshot and a DEM grain exceeded 24 m by the last snapshot. These failures were grounds to stop after one pilot per arm. [Pilot records](../Results/pilot.csv) include the failed measurements. The regularized model is still experimental.

The deployment profile fits scalar thresholds on 8,192 training windows per arm, balanced in Hybrid. A first classifier uses own travel, maximum travel in the coarse neighbourhood and surface travel. A second classifier uses the actual weighted mean neighbour motion. Both return a binary activation. A negative result clears recurrent state, keeps the grain indexed and sets displacement to zero. The motion decoder's own negative logit preserves its updated recurrent state. The head maps the predicted vector to a bounded radial activation before the two edge passes. Its width is the training 85th percentile of displacement magnitude. This bounds the proposal but does not guarantee a bound on the total displacement after exchange.

The fractions used to fit thresholds were development choices after observing instability. Own motion uses the 10th percentile and coarse neighbourhood motion the 70th percentile on positive rows, while the neighbour classifier uses the 80th percentile on receiver rows. The original surface cutoff is retained. The coarse threshold uses a proxy derived from recorded neighbour means, which differ from maxima in production. Receiver recall for the second gate alone on the calibration sample is only about one fifth. The improved full-bed stability and time come with an explicit risk of under-transmitting small motions or leaving unsupported grains stationary. Neither gate is a physical equilibrium solver.

The DLL evaluates all grain IDs in the spatial index. It schedules a single 400 Hz state for the whole bed. No special collision impulse, gravity step, analytic friction update or geometric overlap repair follows the neural output. The model still embeds assumptions through its geometry, basis functions, radial message structure and activity decisions. It has no independent spin state or persistent pair-indexed friction history.

## Reproduce

Run from the SIFT root on Windows. Use Python 3, NumPy, CPU PyTorch and LLVM-MinGW. Regenerate the DEM data, MPM windows and evolutionary winners following the links above. Keep raw records in Checks/Examm10. The fit reads only the samples named train and valid. To replay the frozen build, skip fitting and use the shipped JSON and shaders.

~~~powershell
$src = 'Approaches/13-EXAMM-10'
$work = 'Checks/Examm10'
foreach ($arm in 'DEM','MPM','Hybrid') {
    python -B "$src/Train/Fit.py" $work $arm
    if ($LASTEXITCODE) { throw "Decoder fitting failed for $arm" }
}
~~~

Run the [edge fitting steps](../Results/edge.md) and then regenerate shader sources and the Windows DLL.

~~~powershell
python -B "$src/Train/Bed.py" $work
python -B "$src/Train/Export.py"
./Tools/Build-EXAMM10.ps1 -Compiler clang++.exe
~~~

[Parity](../Check/Parity.md) checks the learned functions on fixed windows. [Full-scale checks](../Check/Methods.md) exercise spatial indexing, step counts, the moving tool, shader dispatch and fresh-state handling. These measurements address different sources of error.
