"""Estimate native free-fall acceleration and spacing using only training prefixes."""
import argparse
import itertools
import json
import os
from pathlib import Path
from struct import unpack
for name in ("NUMEXPR_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
import numpy as np

def varint(s, i):
    value = 0
    for shift in range(0, 70, 7):
        b = s[i]
        value |= (b & 127) << shift
        i += 1
        if b < 128:
            return value, i
    raise ValueError("Invalid protobuf integer")

def fields(s):
    i = 0
    while i < len(s):
        tag, i = varint(s, i)
        if tag & 7 != 2:
            raise ValueError("Expected length-delimited SequenceExample fields")
        size, i = varint(s, i)
        end = i + size
        if end > len(s):
            raise ValueError("Truncated protobuf")
        yield tag >> 3, s[i:end]
        i = end

def frames(record, dimension):
    lists = dict(fields(record))[2]
    for _, entry in fields(lists):
        values = dict(fields(entry))
        if values[1] != b"position":
            continue
        for _, item in fields(values[2]):
            raw = dict(fields(dict(fields(item))[1]))[1]
            yield np.frombuffer(raw, dtype="<f4").reshape(-1, dimension)
        return
    raise ValueError("Missing position sequence")

def read_prefix(root, name, dim, max_records=4):
    # Only complete records. The last TFRecord may end inside a payload.
    with (root / (name + "-train-part.tfrecord")).open("rb") as stream:
        total = os.fstat(stream.fileno()).st_size
        for index in range(max_records):
            at = stream.tell()
            if at + 16 > total:
                break
            size, _ = unpack("<QI", stream.read(12))
            if at + 16 + size > total:
                break
            payload = memoryview(stream.read(size))
            data = np.stack(list(itertools.islice(frames(payload, dim), 7))).astype(np.float64)
            stream.seek(4, 1)
            yield index, data

def spacing(p):
    # Distances to every grain for an evenly sampled subset. Chunk for bounded RAM.
    ids = np.linspace(0, len(p) - 1, min(len(p), 1024), dtype=np.int64)
    out = []
    for start in range(0, len(ids), 32):
        batch = ids[start:start + 32]
        delta = p[batch, None, :] - p[None, :, :]
        d2 = np.einsum("ijk,ijk->ij", delta, delta)
        d2[np.arange(len(batch)), batch] = np.inf
        out.append(np.sqrt(d2.min(axis=1)))
    return np.concatenate(out)

def stats(values):
    return dict(zip(("q10", "median", "q90"), np.quantile(values, (.1,.5,.9)).tolist()))

def measure(root, name, dim, dt):
    rows = []
    accelerations, distances = [], []
    for idx, pos in read_prefix(root, name, dim):
        y = pos[:,:,1]
        height = y[0].max() - y[0].min()
        threshold = y[0].min() + .20 * height
        eligible = np.all(y > threshold, axis=0)
        if not np.any(eligible):
            raise ValueError("Empty free-fall mask")
        # Magnitude of the native downward acceleration in the early frames.
        a = -np.diff(y[:,eligible], n=2, axis=0).ravel() / (dt * dt)
        d = spacing(pos[0])
        rows.append(dict(record=idx, grains=len(pos[0]), eligible=int(eligible.sum()),
                         lower=pos[0].min(axis=0).tolist(), upper=pos[0].max(axis=0).tolist(),
                         acceleration=stats(a), nearest=stats(d)))
        accelerations.append(a)
        distances.append(d)
    if not rows:
        raise ValueError("No complete training trajectories")
    return dict(dt=dt, dimensions=dim, acceleration=stats(np.concatenate(accelerations)),
                nearest=stats(np.concatenate(distances)), records=rows)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--dt", type=float, default=.0025)
    args = parser.parse_args()
    results = {name: measure(args.directory,name,dim,args.dt) for name,dim in [("Sand",2),("Sand-3D",3)]}
    print(json.dumps(results, indent=2, allow_nan=False))
