"""Remove projected EXAMM input channels and their incident weights structurally.

The caller selects the same ordered columns in the feature projection and bias.
Feedback codes occupy the final output-rank input slots, never pruned here.
"""
from copy import deepcopy
from operator import index


def _dependencies(graph):
    """Input channels reaching each node, including through recurrent links."""
    roots = [{v["input"]} if v["input"] >= 0 else set() for v in graph["nodes"]]
    changed = True
    while changed:
        changed = False
        for e in graph["edges"]:
            a, b = roots[e["src"]], roots[e["dst"]]
            if not a.issubset(b):
                b.update(a)
                changed = True
    return roots


def required(graph):
    """Return protected projected inputs in the current projection's coordinates."""
    features = graph["inputs"] - graph["outputs"]
    nodes = graph["nodes"]
    protected = {nodes[i]["input"] for i in graph["state"]}
    # An indispensable upstream input can also feed a recurrent hidden unit.
    for v, upstream in zip(nodes, _dependencies(graph)):
        if v["input"] < 0 and len(upstream) == 1:
            protected.update(upstream)
    return sorted(i for i in protected if 0 <= i < features)


def prune(graph, keep):
    """Return an independent graph with compact input, node and state indices."""
    width = graph["inputs"]
    features = width - graph["outputs"]
    keep = [index(k) for k in keep]
    if not keep or keep != sorted(set(keep)) or keep[0] < 0 or keep[-1] >= features:
        raise ValueError("Keep a nonempty sorted set of projected channel indices")
    missing = set(required(graph)).difference(keep)
    if missing:
        raise ValueError(f"Required projected channels missing: {sorted(missing)}")
    result = deepcopy(graph)
    if len(keep) == features:
        return result

    channels = keep + list(range(features, width))
    inputs = {old: new for new, old in enumerate(channels)}
    nodes, remap = [], {}
    for old, node in enumerate(result["nodes"]):
        channel = node["input"]
        if channel >= 0:
            if channel not in inputs:
                continue
            node["input"] = inputs[channel]
        remap[old] = len(nodes)
        # Preserve original evolutionary innovation numbers for provenance.
        node.setdefault("innovation", node["id"])
        node["id"] = len(nodes) + 1
        nodes.append(node)
    edges = [dict(e, src=remap[e["src"]], dst=remap[e["dst"]])
             for e in result["edges"] if e["src"] in remap and e["dst"] in remap]
    state = [remap[i] for i in graph["state"]]
    result.update(nodes=nodes, edges=edges, state=state, inputs=len(channels),
                  parameters=len(nodes) + len(edges))
    if state != sorted({e["src"] for e in edges if e["lag"]}) or not all(_dependencies(result)):
        raise ValueError("Pruning would disconnect a required state, hidden unit or output")
    for key in ("valid_mse", "reset_mse"):
        result.pop(key, None)
    return result
