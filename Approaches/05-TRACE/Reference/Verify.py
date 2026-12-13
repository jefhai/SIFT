"""CPU-only independent implementation of the pinned TRACE Sand-3D forward pass.

The executable inputs are this file and PyTorch. The checkpoint remains external.
See README.md for source revision, scope and differences from Sift.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import torch
from torch import nn
from torch.nn import functional as F


SHA256 = "c73675dd43e1627f64c589c0d0b1c61ac85cc89cfeb77c95b43cda2a5e672a57"
REVISION = "7c2ec2618b63f226f17cca9eb27dcb16ec784d0a"


def check(ok, why):
    if not ok:
        raise ValueError(why)


def mlp(inputs, outputs=128, final_activation=True):
    """Match the stored net.0, net.2 and net.3 names."""
    modules = [nn.Linear(inputs, 128), nn.SiLU(), nn.LayerNorm(128), nn.Linear(128, outputs)]
    if final_activation:
        modules.append(nn.SiLU())
    return nn.ModuleDict({"net": nn.Sequential(*modules)})


class Network(nn.Module):
    def __init__(self):
        super().__init__()
        for name in ("stats_fitted", "input_stats_fitted", "box_size", "feat_clip"):
            self.register_buffer(name, torch.zeros(1))
        for name, size in (("edge_norm", 7), ("vel_norm", 3), ("accel_norm", 3)):
            normalizer = nn.Module()
            normalizer.register_buffer("mean", torch.zeros(size))
            normalizer.register_buffer("std", torch.ones(size))
            setattr(self, name, normalizer)
        self.node_encoder, self.edge_encoder = mlp(11), mlp(7)
        self.edge_memory = nn.ModuleDict({
            "k_proj": nn.Linear(128, 128), "v_proj": nn.Linear(128, 128),
            "birth_init": mlp(7, 16, False), "gru": nn.GRUCell(256, 16)
        })
        self.edge_memory.query = nn.Parameter(torch.zeros(1, 128))
        self.processor = nn.ModuleList([
            nn.ModuleDict({"edge_mlp": mlp(400), "node_mlp": mlp(256),
                           "node_norm": nn.RMSNorm(128, eps=1e-6)})
            for _ in range(8)
        ])
        # The published state includes a second list. Its forward loop only
        # uses the per-block node_norm above. Keep both for strict loading.
        self.processor_norms = nn.ModuleList([nn.RMSNorm(128, eps=1e-6) for _ in range(8)])
        self.node_decoder = mlp(128, 3, False)
        self.force_decoder = nn.ModuleDict({
            "force_mlp": mlp(144), "normal_head": nn.Linear(128, 1),
            "tangent_head": nn.Linear(128, 3), "friction_head": nn.Linear(128, 1)
        })

    def forward(self, p, v, cfg, previous, reverse=False):
        # Sand type 0. Displacements are per frame in the checkpoint's units.
        r = cfg["radius"]
        n = len(p)
        walls = torch.cat((p-r, self.box_size-p-r), 1).clamp(0, self.feat_clip.item()) / self.feat_clip
        node = torch.cat((walls, (v-self.vel_norm.mean)/self.vel_norm.std,
                          p.new_full((n, 1), r), p.new_zeros((n, 1))), 1)
        h = self.node_encoder.net(node)
        ii, jj = torch.triu_indices(n, n, 1)
        d2 = (p[jj]-p[ii]).square().sum(1)
        active = (d2 > 1e-12) & (d2 < (2*r*cfg["skin_factor"])**2)
        a, b = ii[active], jj[active]
        if reverse:
            a, b = a.flip(0), b.flip(0)
        ids = (a*n+b).tolist()
        check(len(ids) > 0, "This fixture requires a nonempty graph")
        delta = p[b]-p[a]
        length = (delta.square().sum(1, keepdim=True)+1e-12).sqrt()
        raw = torch.cat((delta, v[b]-v[a], length), 1)
        features = (raw-self.edge_norm.mean)/self.edge_norm.std
        encoded = self.edge_encoder.net(features)
        init = self.edge_memory.birth_init.net(features)
        old = torch.stack([previous.get(key, init[j]) for j, key in enumerate(ids)])
        src = torch.cat((a, b))
        dst = torch.cat((b, a))
        # Independent per-node softmax. Each undirected edge participates
        # once at each endpoint with the same encoded key and value.
        key = self.edge_memory.k_proj(encoded)
        value = self.edge_memory.v_proj(encoded).repeat(2, 1)
        scores = (key*self.edge_memory.query).sum(1).repeat(2) * 128**-.5
        pooled = torch.zeros_like(h)
        for i in range(n):
            mask = src == i
            if mask.any():
                pooled[i] = torch.softmax(scores[mask], 0) @ value[mask]
        signal = torch.cat((encoded, (pooled[a]+pooled[b])*.5), 1)
        memory = self.edge_memory.gru(signal, old)
        # Reverse the first six features. Re-encode the reverse direction,
        # but share the pair's single persistent 16-component memory.
        opposite = features.clone()
        opposite[:, :6].neg_()
        edges = torch.cat((encoded, self.edge_encoder.net(opposite)), 0)
        common = torch.cat((edges, memory.repeat(2, 1)), 1)
        for block in self.processor:
            msg = block.edge_mlp.net(torch.cat((common, h[dst], h[src]), 1))
            aggregate = torch.zeros_like(h).index_add_(0, dst, msg)
            update = block.node_mlp.net(torch.cat((h, aggregate), 1))
            h = h + block.node_norm(update)
        external = self.node_decoder.net(h)
        decoder = self.force_decoder
        z = decoder.force_mlp.net(torch.cat((memory, encoded), 1))
        normal = F.softplus(decoder.normal_head(z))
        shear = decoder.tangent_head(z)
        mu = .1+.9*decoder.friction_head(z).sigmoid()
        shear = shear * (mu*normal/(shear.norm(dim=1, keepdim=True)+1e-8)).clamp_max(1)
        direction = -delta/(length+1e-8)
        force = direction*normal + shear
        internal = torch.zeros_like(h[:, :3]).index_add_(0, a, force).index_add_(0, b, -force)
        accel = external+internal  # The authors use unit particle masses.
        scaled = (accel-self.accel_norm.mean)/self.accel_norm.std
        check(all(torch.isfinite(x).all() for x in (scaled, accel, memory, normal, shear, mu)), "Nonfinite output")
        check((normal >= 0).all() and (mu >= .1).all() and (mu <= 1).all(), "Force head range")
        check((shear.norm(dim=1, keepdim=True) <= mu*normal+1e-9).all(), "Coulomb bound")
        balance = internal.double().sum(0).abs().max().item()
        check(balance < 1e-8, "Internal acceleration imbalance")
        stats = dict(edges=len(ids), retained=sum(i in previous for i in ids),
                     max_abs_internal_sum=balance, max_abs_acceleration=accel.abs().max().item(),
                     max_abs_tangent_dot=(direction*shear).sum(1).abs().max().item(),
                     first_node_acceleration=accel[0].tolist())
        return accel, dict(zip(ids, memory.unbind())), stats


@torch.inference_mode()
def verify(file):
    torch.set_num_threads(1)
    torch.manual_seed(5201)
    raw = file.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == SHA256, "Unexpected Sand-3D checkpoint SHA-256")
    checkpoint = torch.load(io.BytesIO(raw), weights_only=True, map_location="cpu")
    cfg = checkpoint["config"]
    weights = checkpoint["model_state_dict"]
    check([cfg[k] for k in ("dim", "memory", "hidden_dim", "memory_dim", "num_layers",
                             "normalize_inputs", "boundary_features")] == [3, "st", 128, 16, 8, True, True],
          "Unexpected checkpoint configuration")
    net = Network().eval()
    net.load_state_dict(weights, strict=True)
    check(all(w.device.type == "cpu" and torch.isfinite(w).all() for w in weights.values()), "Invalid weights")
    check(net.stats_fitted.item() and net.input_stats_fitted.item(), "Unfitted checkpoint")
    # A prescribed lattice, an isolated corner, then its return. Each frame
    # is an inference fixture; predictions do not drive the next observation.
    grid = torch.cartesian_prod(torch.arange(3), torch.arange(3), torch.arange(2)).float()
    p = grid*.0148 + torch.tensor([.28, .007, .29])
    v = torch.sin(torch.arange(p.numel()).reshape_as(p)*.29)*.0002
    away = p.clone()
    away[-1, 0] += .08
    rows, previous = [], {}
    for position in (p, p, away, p):
        acc, state, stats = net(position, v, cfg, previous)
        permuted, perm_state, _ = net(position, v, cfg, previous, reverse=True)
        order_gap = (acc-permuted).abs().max().item()
        memory_gap = max((state[k]-perm_state[k]).abs().max().item() for k in state)
        check(order_gap < 1e-7 and memory_gap < 2e-5, "Edge permutation changed the computation")
        stats.update(max_edge_order_acceleration_gap=order_gap, max_edge_order_memory_gap=memory_gap)
        rows.append(stats)
        if len(rows) == 1:
            first, fresh = acc, state
        elif len(rows) == 2:
            delta = (first-acc).abs().max().item()
            check(delta > 1e-10 and stats["retained"] == len(state), "Memory had no measurable effect")
        elif len(rows) == 4:
            returned = state.keys()-previous.keys()
            check(returned and returned <= fresh.keys(), "Missing returning pairs")
            check(all(torch.equal(state[k], fresh[k]) for k in returned), "Stale state survived separation")
        previous = state
    return dict(revision=REVISION, checkpoint_sha256=SHA256, torch_version=str(torch.__version__),
                device="cpu", config=cfg, state_tensors=len(weights),
                parameter_count=sum(t.numel() for t in net.parameters()),
                buffer_scalars=sum(t.numel() for t in net.buffers()),
                nodes=len(p), frames=rows, max_memory_vs_reset_acceleration_delta=delta,
                reborn_pairs=len(returned))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = json.dumps(verify(args.checkpoint), indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(report+"\n", encoding="utf-8")
    print(report)
