"""Materialize the pinned GNS training and validation prefixes. No test input."""
import argparse
import csv
import hashlib
from http.client import IncompleteRead
import os
from pathlib import Path
import struct
import sys
import time
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "16-EXAMM-13" / "Table5"))
from Inputs import SPLITS, extract, sha256, store

BASE = "https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets"
LIMIT = 1_600_000_000
COUNTS = ((2, "valid", 12), (2, "train", 48), (3, "valid", 6), (3, "train", 20))


def stream(url, count):
    """Read only complete records in a prefix and resume at record boundaries."""
    offset = 0
    generation = None
    stream = None
    try:
        for scene in range(1, count + 1):
            for trial in range(4):
                try:
                    if stream is None:
                        request = Request(url, headers={"Range": f"bytes={offset}-{LIMIT-1}"})
                        stream = urlopen(request, timeout=60)
                        headers = stream.headers
                        if stream.status != 206 or not headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                            raise ValueError("Unexpected byte range")
                        token = headers["x-goog-generation"]
                        if not token or generation and generation != token:
                            raise ValueError("Source generation changed during download")
                        generation = token
                    header = stream.read(12)
                    if len(header) != 12:
                        raise EOFError("Incomplete TFRecord header")
                    size, _ = struct.unpack("<QI", header)
                    if not 0 < size < 100_000_000:
                        raise ValueError("Unexpected record length")
                    payload = stream.read(size)
                    trailer = stream.read(4)
                    if len(payload) != size or len(trailer) != 4:
                        raise EOFError("Incomplete TFRecord payload")
                    break
                except (OSError, EOFError, IncompleteRead):
                    if stream:
                        stream.close()
                    stream = None
                    if trial == 3:
                        raise
                    time.sleep(2 ** trial)
            digest = hashlib.sha256(header)
            digest.update(payload)
            digest.update(trailer)
            yield scene, offset, payload, generation, digest.hexdigest()
            offset += 16 + size
    finally:
        if stream:
            stream.close()


def prepare(out):
    size = 0
    seen = set()
    for dim, split, count in COUNTS:
        url = f"{BASE}/{SPLITS[dim].name}/{split}.tfrecord"
        folder = out / split
        folder.mkdir(parents=True, exist_ok=True)
        for i, start, payload, generation, digest in stream(url, count):
            points = extract(payload, dim)
            point_hash = hashlib.sha256(memoryview(points).cast("B")).hexdigest()
            if point_hash in seen:
                raise ValueError("Duplicate positions across splits")
            seen.add(point_hash)
            size += points.nbytes + 16
            if size > LIMIT:
                raise ValueError(f"Storage cap reached at {split} D{dim}-{i}, {size}")
            info = store(folder, dim, i, points)
            info.pop("test_sha256")
            print(f"{split} D{dim}-{i} N={len(points[0])} total={size}", flush=True)
            yield dict(split=split, **info, positions_sha256=point_hash,
                       record_sha256=digest, offset=start, length=len(payload) + 16,
                       generation=generation, url=url)


def verify(out):
    """Check the staged inputs and compare against test digests without reading test data."""
    source = HERE / "manifest.csv"
    if sha256(source) != sha256(out / "manifest.csv"):
        raise ValueError("Manifest mismatch")
    with source.open(encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f))
    with (HERE.parents[1] / "16-EXAMM-13" / "Table5" / "inputs.csv").open(
            encoding="ascii", newline="") as f:
        test = list(csv.DictReader(f))
    expected = [(d, split, i) for d, split, n in COUNTS for i in range(1, n + 1)]
    if [(int(r["dim"]), r["split"], int(r["scene"])) for r in rows] != expected:
        raise ValueError("Unexpected input order")
    seen = set()
    for (dim, split, scene), row in zip(expected, rows):
        path = out / split / f"D{dim}-{scene}.bin"
        n = int(row["particles"])
        header = struct.pack("<4I", dim, scene, n, 302)
        if path.stat().st_size != 16 + n * 302 * 16:
            raise ValueError(f"Incorrect size of {path}")
        with path.open("rb") as f:
            if f.read(16) != header:
                raise ValueError(f"Incorrect header in {path}")
            points = f.read()
        positions = hashlib.sha256(points).hexdigest()
        binary = hashlib.sha256(header)
        binary.update(points)
        if positions != row["positions_sha256"] or binary.hexdigest() != row["sha256"]:
            raise ValueError(f"Digest mismatch in {path}")
        if positions in seen:
            raise ValueError(f"Repeated positions in {path}")
        seen.add(positions)
        # A test file with identical data could have another ordinal. Repack
        # that ordinal in the header before comparing the Table 5 digest.
        for other in test:
            if int(other["dim"]) == dim and int(other["particles"]) == n:
                check = hashlib.sha256(struct.pack("<4I", dim, int(other["scene"]), n, 302))
                check.update(points)
                if check.hexdigest() == other["sha256"]:
                    raise ValueError(f"Exact duplicate of a test scene in {path}")
    print(f"Verified {len(seen)} distinct inputs against {len(test)} archived test digests.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--verify", action="store_true", help="Check existing files offline")
    args = parser.parse_args()
    if args.verify:
        verify(args.out)
        return
    args.out.mkdir(parents=True, exist_ok=True)
    temp = args.out / "manifest.tmp"
    with temp.open("w", newline="", encoding="ascii") as f:
        for k, row in enumerate(prepare(args.out)):
            if k == 0:
                writer = csv.DictWriter(f, fieldnames=row.keys(), lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            f.flush()
    reference = HERE / "manifest.csv"
    if reference.exists() and sha256(reference) != sha256(temp):
        raise ValueError("Downloaded data differ from the pinned manifest")
    os.replace(temp, args.out / "manifest.csv")
    if reference.exists():
        verify(args.out)


if __name__ == "__main__":
    main()
