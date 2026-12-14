# EXAMM‑15 proposal and selection host

[Build adapter](Build.py) · [Python callback](Host.py) · [Selection controls](Check.py) · [Underlying C++ host](../../13-EXAMM-10/Evolution/Search.cpp)

The host calls the [EXACT implementation](https://github.com/travisdesell/exact/tree/16c19994e5cab1869fd50ec7b2a78edc62af8b32) through the existing [Windows fitness build](../../03-EXAMM/ContactLab/fitness/Build.ps1). The build adapter checks each source substitution and writes the derived C++ host to the requested output path. Existing scene code stays unchanged.

## Selection protocol

1. EXACT proposes an RNN from two islands of six members. New proposals use three mutation operations and simple tanh units. At rank 8 the initial network has 20 inputs, one self-recurrent hidden unit and eight outputs. The full-rank control has 28 inputs and 16 outputs. Both use 12 projected edge and context features.
2. CPU stochastic backpropagation through time fits each candidate on auxiliary sequences. The optimizer retains the candidate's weights at its best auxiliary validation error. The [graph exporter](../../13-EXAMM-10/Evolution/Graph.h) recovers reachable connections and verifies the auxiliary loss against EXACT.
3. Eligibility requires all input and output nodes, one to three hidden units, depth at most three, a feedback cycle, recurrent lag one and one to three state words. Ineligible proposals receive a penalty of at least 1,000. Restricting the node type and recurrence budget limits the architecture search.
4. For each eligible candidate the host writes its graph, emits the candidate ID and waits for the Python loss. The reply must identify that same candidate and give a finite value in [0, 1000). The callback supplies the entire eligible selection score. EXACT receives it **before** island insertion, so it can influence subsequent proposals. A failed callback terminates the search.
5. The host checks the running best after every insertion and reloads the final serialized genome. Python audits every callback score against the candidate log and verifies the winner minimizes external loss.

[Evolve.py](../Evolve.py) scores complete 32-update pair histories from withheld training scenes. Only the first step receives the original birth memory. Subsequent steps consume the proposed cell’s own output. This fitness uses no scene integrator. The optional rank 16 setting must match between Build.py, Evolve.py and the fixtures. The synthetic control command below uses rank 8.

The callback accepts a graph dictionary. Every edge stores node indices, lag and weight. Read prior states before updating them. Outputs follow each node's output index. Equal-weight or structurally similar proposals can appear more than once and receive independent scores.

## Usage

From the SIFT root, using a fit build generated with the linked Windows script, Python with NumPy and LLVM-MinGW, run the following commands. Choose a fresh scratch output directory and point `$fixtures` to an existing auxiliary dataset.

~~~powershell
$hostDir = 'Approaches/18-EXAMM-15/Search'
$bin = 'Checks/Exp15/Bin'
$fixtures = 'Checks/Examm13/Evolution/Search'
python.exe -B "$hostDir/Build.py" clang++.exe Checks/fitbuild $bin
python.exe -B "$hostDir/Check.py" "$bin/Host.exe" $fixtures Checks/Exp15/Controls
~~~

The [EXAMM‑13 search](../../16-EXAMM-13/Evolution/README.md) provides a convenient control dataset. The required files are `train.bin` and `valid.bin` containing little-endian float32 windows shaped [windows, 32, 28] with 20 inputs and eight targets, `valid.mask` containing one byte per validation step with at least one positive event, and `schema.csv` with x00 through x19 and y00 through y07. At least 16 validation windows are needed for parity checks. Call `Host.search(exe, fixtures, out, score, seed=15001, budget=24, iterations=2)` with a fresh output directory. Results include `audit.json`, `Run/candidates.csv`, eligible graph files under `Run/proposals`, and the winning graph, genome and parity data under `Run`.

## CPU control results

Using the archived 13 fixtures with seed 15001, 24 proposals and two optimizer iterations, minimizing the candidate ID selected ID 1 among eight eligible candidates. Minimizing the reciprocal of one plus the ID selected ID 24 among 15 eligible candidates. Both exported winners matched their submitted graphs exactly. Independent NumPy replay differed from the float32 parity outputs by less than 3 × 10⁻⁸. These synthetic checks exercise the score path and serialization. They carry no physics or acceleration claim.
