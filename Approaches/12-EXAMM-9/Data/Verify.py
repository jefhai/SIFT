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
    hashes = ["folder,initial_sha256,particles_sha256,pose_sha256"]
    inputs = {}
    train = defaultdict(list)
    for index, row in enumerate(cases):
        name, split, family = (row[key] for key in ("folder", "split", "family"))
        assert split == ("train" if index < 800 else "valid" if index < 900 else "test")
        assert name == f"{index+1:04d}-{family}-{split}"
        source = root / name
        data = json.loads((source / "input.json").read_text())
        assert data["name"] == name and data["split"] == split and data["family"] == family
        assert data["seed"] == int(row["seed"]) == 7439581 + 100003 * index
        assert data["frames"] == int(row["frames"]) == 97
        assert data["grains"] == int(row["grains"]) == 144
        assert data["substeps"] == 224 and float(row["dt"]) == data["dt"] == 1 / 120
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
        hashes.append(f"{name},{key},{digest(raw)},{digest(raw_pose)}")
        if split == "train":
            # Diagnostics are excluded from archived inputs and never features.
            travel = np.linalg.norm(np.diff(trajectory[..., :3], axis=0), axis=-1)
            train[family].append((data["plate_ticks"] > 0, data["peak_overlap"], data["max_speed"],
                                  (travel > .00004).mean(), (trajectory[..., 1] < 0).mean()))
        for key in ("peak_overlap", "max_speed", "contact_ticks", "plate_ticks"):
            del data[key]
        inputs[name] = json.dumps(data, separators=(",", ":"))
    assert len(train) == 10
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
