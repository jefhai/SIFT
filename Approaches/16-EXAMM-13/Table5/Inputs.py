"""Create exact-coordinate Sand test inputs for the Table 5 replay.

Usage: python -B Inputs.py PATH_TO_OFFICIAL_TEST_OBJECTS OUTPUT_DIRECTORY

See ../../09-EXAMM-6/Paper/README.md for the four source downloads.
The initial two frames are observations. Frames 2 through 301 are only targets.
Each binary starts with four little-endian uint32 values (dimension, one-based
scene, particles, frames), then little-endian float32 [time, particle, 4].
Coordinates retain the original frame, Y up, with zero in unused components.
"""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import struct
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "09-EXAMM-6" / "Paper"))
from records import SPLITS, _bytes, _feature, _fields, check_sizes, decode, index_test, sha256


def extract(payload, dim):
    # The previous TRACE replay's decoder checks frame count, lengths, finite
    # coordinates and material type (all type 6). It translates to zero-based
    # coordinates. Copy the original bits directly to avoid rounding on undo.
    shifted = decode(payload, dim)
    original = np.zeros((*shifted.shape[:2], 4), dtype="<f4")
    root = dict(_fields(memoryview(payload)))
    for i, (_, frame) in enumerate(_fields(_feature(root[2], b"position"))):
        if i == len(original):
            break
        original[i, :, :dim] = np.frombuffer(_bytes(frame), "<f4").reshape(-1, dim)
    if not np.array_equal(original[:, :, :dim] - np.float32(SPLITS[dim].lower), shifted):
        raise ValueError("Position data disagree with the previous TRACE replay")
    return original


def store(folder, dim, scene, points):
    frames, count, _ = points.shape
    if frames != 302 or np.any(points[:, :, dim:] != 0):
        raise ValueError("Unexpected time span or padding")
    path = folder / f"D{dim}-{scene}.bin"
    header = struct.pack("<4I", dim, scene, count, frames)
    digest = hashlib.sha256(header)
    digest.update(memoryview(points).cast("B"))
    expected = digest.hexdigest()
    if not path.exists():
        temp = path.with_suffix(".part")
        with temp.open("wb") as f:
            f.write(header)
            points.tofile(f)
        if temp.stat().st_size != len(header) + points.nbytes or sha256(temp) != expected:
            raise OSError(f"Failed to verify {temp.name}")
        os.replace(temp, path)
    elif sha256(path) != expected:
        raise ValueError(f"Unexpected existing data in {path.name}")
    return dict(dim=dim, scene=scene, particles=count, frames=frames, file=path.name,
                sha256=expected, test_sha256=SPLITS[dim].sha256)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = []
    for dim in (2, 3):
        source, offsets = index_test(args.data, dim)
        sizes = []
        with source.open("rb") as f:
            for scene, (start, size) in enumerate(offsets, 1):
                f.seek(start)
                points = extract(f.read(size), dim)
                sizes.append(points.shape[1])
                rows.append(store(args.out, dim, scene, points))
                del points
        check_sizes(dim, sizes)
        print(f"{dim}D: {len(sizes)} scenes, {sum(sizes)} particles, {min(sizes)}-{max(sizes)} per scene.", flush=True)
    temp = args.out / "index.tmp"
    with temp.open("w", encoding="ascii", newline="") as f:
        table = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        table.writeheader()
        table.writerows(rows)
    expected = HERE / "inputs.csv"
    if expected.exists() and temp.read_bytes() != expected.read_bytes():
        raise ValueError("Data manifest mismatch")
    os.replace(temp, args.out / "index.csv")


if __name__ == "__main__":
    main()
