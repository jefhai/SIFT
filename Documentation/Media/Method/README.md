# Inside EXAMM - 7

These original diagrams explain the [deployed solver](../../../Approaches/10-EXAMM-7/README.md). The figure numbers identify related topics in [TRACE v2](https://arxiv.org/html/2609.02991v2). The two methods use different recurrent cells, decoders and training procedures.

| EXAMM - 7 diagram | Related TRACE figures | Operations |
|---|---|---|
| [Graph and memory](Graph.svg) | [2](https://arxiv.org/html/2609.02991v2#S2.F2), [3](https://arxiv.org/html/2609.02991v2#S2.F3), [5](https://arxiv.org/html/2609.02991v2#S2.F5) | Contact detection, history lookup and neighbouring contacts |
| [Recurrent cell and decoder](Recurrent.svg) | [4](https://arxiv.org/html/2609.02991v2#S2.F4), [6](https://arxiv.org/html/2609.02991v2#S2.F6) | Scalar Δ-RNN, direct impulses and limits |
| [Model selection](Training.svg) | [7](https://arxiv.org/html/2609.02991v2#S2.F7) | Supervised contact sequences, evolution and validation |

## Graph and memory

![Graph construction, pooling and per-contact state](Graph.svg)

[Gather and Solve](../../../Approaches/10-EXAMM-7/Contacts.hlsl) rebuild contacts at predicted positions. [Eight fitted coefficients](../../../Approaches/10-EXAMM-7/Context.h) score contacts and pool scores at each grain. With weighting on, the pair multiplier is the smaller endpoint gain times the contact score, capped at one. The simulator also limits each endpoint by contact count and total score. This weighting acts on the **decoded impulses**. The recurrent cell receives no pooled context.

An active owner looks up its neighbour by ID, discarding a previous normal if it almost perfectly reverses. It writes the current normal, ID and half-precision state to the next bank. Wake-up and synchronized contacts across local substep regions restart history.

## Recurrent cell and decoder

![Scalar Δ-RNN equations and two bounded impulse channels](Recurrent.svg)

The [frozen pair shader](../../../Approaches/10-EXAMM-7/Evolution/Pair.hlsl) uses a Δ-RNN where TRACE uses a GRU. The diagram's w₀ through w₅ are the six coefficients in node n11. Its input v equals −0.061896982 times the encoded normal damping feature n8. With constant damping, the scalar tracks how many updates the contact has survived. The readout also sees current grain features. Resetting history every step slightly improved the [held-out pair score](../../../Approaches/10-EXAMM-7/Evolution/README.md), so this test does not establish a benefit from recurrence.

For positive overlap d (zero when separated), closing speed u, slip speed s, interval Δt, stiffness k and reduced mass m, the local speed V is the larger of 10⁻⁸ and √(u² + (d/Δt)²). The normal cap is max(0, u + √(u² + k d²/m)). The separate friction fit uses 402 sliding examples. Solver limits on positive work and combined contacts still apply after decoding.

## Model selection

![Training cases, validation criteria and the three search winners](Training.svg)

The [EXAMM search](../../../Approaches/10-EXAMM-7/Evolution/Search.cpp) used chronological DEM contact sequences and projected impulse targets. Deployment required one or two persistent values, at most 64 active parameters and supported delay inputs. [Validation loss](../../../Approaches/10-EXAMM-7/Evolution/Direct.h) adds normal and shear errors, 0.25 times work error, 0.10 times each drift and penetration error and 0.15 times slow-contact error. Selection adds 0.00002 per state value, 0.000001 per parameter and 0.000005 per nonlinear operation. These costs are estimates. The [winner](../../../Approaches/10-EXAMM-7/Evolution/winner.json) has a cost penalty of 0.000157.

The 5.57% reduction compares the selected network with the analytical control on prescribed contact states in 33 held-out simulations. It measures mean three-dimensional impulse error against the original DEM labels. [Whole-scene rollout and runtime measurements](../../../Approaches/10-EXAMM-7/Results/README.md) answer separate questions.
