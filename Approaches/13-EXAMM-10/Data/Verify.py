"""Validate the binary corpus and archive only inputs and digests."""
import argparse
import csv
import hashlib
import json
import pathlib
from collections import Counter, defaultdict

import numpy as np


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=pathlib.Path)
    parser.add_argument("--out", type=pathlib.Path, required=True)
    args = parser.parse_args()
    root = args.root
    out = args.out
    manifest = (root / "manifest.csv").read_text()
    cases = list(csv.DictReader(manifest.splitlines()))
    assert len(cases) == 1000
    seed_ids = set()
    initials = set()
    counts = Counter()
    hashes = ["folder,initial_sha256,particles_sha256,pose_sha256,transfer_sha256"]
    inputs = {}
    train = defaultdict(list)
    pulses = defaultdict(list)
    transfer_count = 0
    for index, row in enumerate(cases):
        name, split, family = (row[key] for key in ("folder", "split", "family"))
        assert split == ("train" if index < 800 else "valid" if index < 900 else "test")
        assert name == f"{index+1:04d}-{family}-{split}"
        source = root / name
        data = json.loads((source / "input.json").read_text())
        assert data["name"] == name and data["split"] == split and data["family"] == family
        assert data["seed"] == int(row["seed"]) == 240172901 + 104729 * index
        assert data["frames"] == int(row["frames"]) == 97
        assert data["grains"] == int(row["grains"]) == 144
        assert data["substeps"] == 80 and float(row["dt"]) == data["dt"] == 1 / 400
        assert data["half_x"] == float(row["half_x"]) and data["half_z"] == float(row["half_z"])
        assert data["seed"] not in seed_ids
        seed_ids.add(data["seed"])
        raw = (source / "particles.bin").read_bytes()
        trajectory = np.frombuffer(raw, "<f4").reshape(97, 144, 4)
        raw_pose = (source / "pose.bin").read_bytes()
        pose = np.frombuffer(raw_pose, "<f4").reshape(97, 5)
        assert np.isfinite(trajectory).all() and np.isfinite(pose).all()
        radii = trajectory[..., 3]
        assert (radii == radii[0]).all()
        assert (radii >= np.float32(.00072)).all() and (radii <= np.float32(.00117)).all()
        key = digest(trajectory[0].tobytes())
        assert key not in initials
        initials.add(key)
        counts[split, family] += 1
        aux = source/"transfer.bin"
        assert aux.is_file() == family.startswith("Pulse")
        aux_hash = ""
        if aux.is_file():
            transfer_count += 1
            raw_aux = aux.read_bytes()
            aux_hash = digest(raw_aux)
            extra = np.frombuffer(raw_aux, "<f4").reshape(96, 144, 4)
            assert np.isfinite(extra).all()
            label = extra[..., 0]
            assert np.isin(label, [0,1,2]).all()
            assert np.all((label[:-1] != 1) | (label[1:] == 1))
            assert np.all((label[:-1] == 0) | (label[1:] != 0))
            assert np.max(np.abs(pose[-1,:3] - pose[0,:3])) > 1e-5
            if split == "train":
                delta = np.linalg.norm(extra[..., 1:], axis=-1)
                pulses[family].append(((label == 1).sum(),(label == 2).sum(),
                    ((label == 2) & (delta > .04)).sum(),(label[-1] == 2).sum(),
                    delta[label == 2].max(initial=0)))
        hashes.append(f"{name},{key},{digest(raw)},{digest(raw_pose)},{aux_hash}")
        if split == "train":
            # Diagnostics are excluded from archived inputs and never features.
            travel = np.linalg.norm(np.diff(trajectory[..., :3], axis=0), axis=-1)
            train[family].append((data["plate_ticks"] > 0, data["peak_overlap"], data["max_speed"],
                                  (travel > .00004).mean(), (trajectory[..., 1] < 0).mean()))
        for key in ("peak_overlap", "max_speed", "contact_ticks", "plate_ticks"):
            del data[key]
        inputs[name] = json.dumps(data, separators=(",", ":"))
    assert len(train) == 10 and len(pulses) == 3 and transfer_count == 300
    summary = {}
    for split, n in [("train", 80), ("valid", 10), ("test", 10)]:
        assert all(counts[split, f] == n for f in train)
        summary[split] = dict(cases=n * 10, each_family=n, centre_steps=n * 10 * 96 * 144)
    summary["unique_initial_frames"] = len(initials)
    families = summary["train_by_family"] = {}
    for name, samples in train.items():
        hits, peak, speed, active, escape = np.array(samples).T
        families[name] = dict(cases_touching_plate=int(hits.sum()), worst_overlap_fraction=round(peak.max(), 6),
                              peak_speed_m_s=round(speed.max(), 6), fraction_moving_over_40_um=round(active.mean(), 6),
                              centre_below_floor_fraction=round(escape.mean(), 8))
    summary["pulse_cases"] = transfer_count
    transfer = summary["train_transfer"] = {}
    for name, samples in pulses.items():
        direct, relayed, loud, retained, peak = np.array(samples).T
        transfer[name] = dict(direct_intervals=int(direct.sum()), relay_intervals=int(relayed.sum()),
            relay_delta_over_40_um=int(loud.sum()), never_direct_relay_ids=int(retained.sum()),
            peak_relay_delta_mm=round(peak.max(),6))
    out.mkdir(parents=True, exist_ok=True)
    for name, data in inputs.items():
        folder = out / "Inputs" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "input.json").write_text(data + "\n", encoding="utf-8", newline="\n")
    (out / "manifest.csv").write_text(manifest, encoding="utf-8", newline="\n")
    (out / "hashes.csv").write_text("\n".join(hashes) + "\n", encoding="utf-8", newline="\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
