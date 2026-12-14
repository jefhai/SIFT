"""Extract 32-step TRACE edge inputs from teacher-forced GNS Sand positions."""
import copy
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

import numpy as np
from scipy.spatial import cKDTree
import torch


APPROACHES = Path(__file__).resolve().parents[1]
SPAN = 32
ORIGIN = {2: 0.1, 3: 0.2}


def load_model(ref, dim):
    """Load the released CPU checkpoint only after verifying the source and weights."""
    if dim not in ORIGIN:
        raise ValueError("Expected dimension 2 or 3")
    ref = Path(ref).resolve()
    pins = APPROACHES / "14-EXAMM-11/Authors/files.json"
    for name, digest in json.loads(pins.read_text()).items():
        if sha256((ref / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"TRACE digest mismatch for {name}")

    package = ref / "trace"
    sys.path.insert(0, str(package))
    try:
        import tracegnn
    finally:
        sys.path.pop(0)
    if Path(tracegnn.__file__).resolve() != package / "tracegnn/__init__.py":
        raise ImportError("tracegnn came from outside the pinned reference")
    ck = torch.load(ref / f"checkpoints/sand{dim}d/trace_{dim}d_final.pt",
                    weights_only=True, map_location="cpu")
    cfg = ck["config"]
    if not (cfg["memory"] == "st" and cfg["normalize_inputs"] and cfg["hidden_dim"] == 128
            and cfg["vel_from_displacement"] and cfg["dt"] == 1. and cfg["constrained_rollout"]):
        raise ValueError("Unexpected teacher configuration")
    cls = tracegnn.Trace2D if dim == 2 else tracegnn.Trace
    model = cls(hidden_dim=cfg["hidden_dim"], memory_dim=cfg["memory_dim"],
                num_layers=cfg["num_layers"], skin_factor=cfg["skin_factor"],
                memory_type=cfg["memory"], normalize_inputs=cfg["normalize_inputs"],
                boundary_features=cfg["boundary_features"])
    model.vel_from_displacement = cfg["vel_from_displacement"]
    model.load_state_dict(ck["model_state_dict"], strict=True)
    return model.cpu().eval(), cfg


def position(data, split, dim, case):
    """Read a pinned scene and shift the lower wall to zero like Authors/Run.py."""
    if split not in ("train", "valid") or dim not in ORIGIN:
        raise ValueError("Expected a 2D or 3D train/valid scene")
    manifest = APPROACHES / "17-EXAMM-14/Data/manifest.csv"
    with manifest.open(newline="", encoding="ascii") as fp:
        row, = (r for r in csv.DictReader(fp) if r["split"] == split
                and int(r["dim"]) == dim and int(r["scene"]) == case)
    n = int(row["particles"])
    path = Path(data) / split / row["file"]
    block = path.read_bytes()
    if (block[:16] != struct.pack("<4I", dim, case, n, 302) or len(block) != 16 + 302*n*16
            or sha256(block).hexdigest() != row["sha256"]
            or sha256(memoryview(block)[16:]).hexdigest() != row["positions_sha256"]):
        raise ValueError(f"Incorrect header, size or digest for {path}")
    p = np.frombuffer(block, "<f4", offset=16).reshape(302, n, 4)
    if not np.isfinite(p).all() or np.any(p[..., dim:] != 0):
        raise ValueError(f"Invalid coordinates or padding in {path}")
    return p[..., :dim] - np.float32(ORIGIN[dim])


def _inside(delta, threshold):
    d2 = delta.square().sum(-1)
    return (d2 > 1.e-12) & (d2 < threshold.square())


def _neighbors(pos, radius, factor, endpoints=None):
    # Tree proposals are a superset. Perform TRACE's strict float32 test on
    # candidates only, then restore the original upper-triangle edge order.
    tree = cKDTree(pos.detach().numpy())
    reach = 2. * factor * float(radius.max()) + 1.e-6
    n = len(pos)
    if endpoints is None:
        pairs = tree.query_pairs(reach, output_type="ndarray")
        ids = np.sort(pairs[:, 0] * n + pairs[:, 1])
    else:
        rows = tree.query_ball_point(tree.data[endpoints], reach)
        i = np.repeat(endpoints, [len(r) for r in rows])
        j = np.concatenate(rows)
        ids = np.unique(np.minimum(i, j) * n + np.maximum(i, j))
    i, j = torch.from_numpy(np.stack(divmod(ids, n))).long()
    keep = _inside(pos[i] - pos[j], factor * (radius[i] + radius[j]))
    return i[keep], j[keep]


def near(self, pos, radius, factor, chunk=4096):
    """CPU replacement for TRACE._find_edges on complete rollout graphs."""
    return _neighbors(pos, radius, factor)


def _windows(x, radius, factor, rng, limit):
    # Every valid birth window contains exactly one multiple of SPAN.
    # Inspect at most 2*SPAN frames around each anchor for a sampled edge.
    cutoff = factor * (radius + radius)
    reach = float(cutoff) + 1.e-6
    found = []
    for t in range(SPAN, len(x)-1, SPAN):
        pairs = cKDTree(x[t].numpy()).query_pairs(reach, output_type="ndarray")
        if limit and len(pairs) > limit:
            pairs = pairs[rng.choice(len(pairs), limit, replace=False)]
        for offset in range(0, len(pairs), 2048):
            i, j = torch.from_numpy(pairs[offset:offset+2048]).long().T
            lo = t - SPAN
            segment = x[lo:min(t+SPAN, len(x)-1)]
            live = _inside(segment[:, i] - segment[:, j], cutoff)
            # t=1 is an empty-history start even for a pair present in frame 0.
            if lo == 0:
                live[0] = False
            left = live[:SPAN+1].flip(0).cumprod(0).sum(0)
            right = live[SPAN+1:].cumprod(0).sum(0)
            ok = (left > 0) & (left <= SPAN) & (left + right >= SPAN)
            found.append(torch.stack([i[ok], j[ok], t+1-left[ok]], 1))
    return torch.cat(found).numpy() if found else np.empty((0, 3), dtype=np.int64)


def _select(x, keys, count, rng):
    # Prefer equal counts of initial contacts and subsequent births. Within
    # each cohort sample across the relative motion distribution.
    initial = np.flatnonzero(keys[:, 2] == 1)
    later = np.flatnonzero(keys[:, 2] > 1)
    n0 = min(len(initial), max(count // 2, count - len(later)))
    chosen = []
    for pool, size in [(initial, n0), (later, count-n0)]:
        if not size:
            continue
        i, j, t = keys[pool].T
        frames = t[:, None] + np.arange(SPAN)
        delta = x[frames, j[:, None]] - x[frames, i[:, None]]
        motion = np.square(np.diff(delta, axis=1)).sum((1, 2))
        for group in np.array_split(pool[np.argsort(motion, kind="stable")], size):
            chosen.append(rng.choice(group))
    return keys[rng.permutation(chosen)]


@torch.no_grad()
def sample(model, cfg, positions, count, seed):
    """Return key=(i,j,birth), normalized attrs, latents and spatial attention.

    Only uninterrupted edges qualify. We use ground-truth displacements and
    the full incident neighborhoods at every step, without forecasting.
    """
    x = torch.from_numpy(positions)
    if (x.ndim != 3 or len(x) != 302 or x.shape[2] != model.dim or count <= 0
            or x.dtype != torch.float32 or model.training):
        raise ValueError("Expected an eval teacher, [302,N,d] float32 positions and positive count")
    n = x.shape[1]
    radii = x.new_full((n,), cfg["radius"])
    rng = np.random.default_rng(seed)
    keys = _windows(x, radii[0], model.skin_factor, rng, max(1024, count*4))
    if len(keys) < count:
        keys = _windows(x, radii[0], model.skin_factor, rng, None)
    if len(keys) < count:
        raise ValueError(f"Only {len(keys)} distinct {SPAN}-frame contacts for {count} requested")
    keys = _select(positions, keys, count, rng)
    result = {"key": keys}
    for name, width in (("attr", 2*model.dim+1), ("latent", 128), ("context", 128)):
        result[name] = np.empty((count, SPAN, width), dtype=np.float32)

    # Spatial attention groups edges independently per endpoint. An ordered
    # incident subgraph therefore retains every contribution to each target.
    # Reuse upstream graph construction on a shallow copy so the caller's
    # model and the released source stay untouched.
    graph = copy.copy(model)
    types = torch.zeros(n, dtype=torch.long)
    for t in range(1, len(x)-1):
        age = t - keys[:, 2]
        active = np.flatnonzero((age >= 0) & (age < SPAN))
        if not len(active):
            continue
        endpoints = np.unique(keys[active, :2])
        i, j = _neighbors(x[t], radii, model.skin_factor, endpoints)
        ids = (i*n + j).numpy()
        wanted = keys[active, 0]*n + keys[active, 1]
        index = np.searchsorted(ids, wanted)
        if not np.array_equal(ids[index], wanted):
            raise ValueError("A selected pair disappeared during the window")
        nodes, local = torch.unique(torch.stack([i, j]), return_inverse=True)
        graph._find_edges = lambda *args: local.unbind()
        pos = x[t, nodes]
        _, edges, attr, *_ = graph._build_graph(pos, pos-x[t-1, nodes], types[nodes], radii[nodes])
        latent = model.edge_encoder(attr)
        context = model.edge_memory._spatial(latent, edges)
        for name, value in (("attr", attr), ("latent", latent), ("context", context)):
            result[name][active, age[active]] = value[index].numpy()
    return result
