"""Read the two official DeepMind Sand test splits without TensorFlow."""
from dataclasses import dataclass
import hashlib
import json
import struct

import numpy as np


@dataclass(frozen=True)
class Split:
    name: str
    lower: float
    frames: int
    scenes: int
    sha256: str
    sizes_sha256: str


# Content digests are from the public test objects. The last column separately
# fingerprints the ordered particle counts in TRACE v2 Tables A.3 and A.4.
SPLITS = {
    2: Split("Sand", 0.1, 321, 30,
             "592d2c74d22a693815123c3793d6b7c3fea4ac58710d969a8408443cadc54c62",
             "8195a9b52a70389fe0c2e8af2fada3345e910d73d9221c3bd0cd96b78a3d6e66"),
    3: Split("Sand-3D", 0.2, 351, 100,
             "8aeffcb30685ca94c356ea347fafde965766247e08e2c80990b551a8df1a078f",
             "7503283567541aef5c80dc807a29efcae684d66b0f90ace602c37244304e05d2"),
}


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(2 ** 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_sizes(dim, sizes):
    digest = hashlib.sha256(",".join(map(str, sizes)).encode("ascii")).hexdigest()
    if digest != SPLITS[dim].sizes_sha256:
        raise ValueError("Scene sizes or order differ from the TRACE v2 appendix")


def index_test(data, dim):
    spec = SPLITS[dim]
    metadata = json.loads((data / (spec.name + ".json")).read_text(encoding="utf8"))
    required = dict(bounds=[[spec.lower, 1.0 - spec.lower]] * dim, dim=dim,
                    sequence_length=spec.frames - 1, dt=0.0025)
    if any(metadata.get(k) != v for k, v in required.items()):
        raise ValueError(f"Unexpected {spec.name} metadata")
    path = data / (spec.name + ".tfrecord")
    # Hash every byte including the TFRecord CRCs, even for a pilot run.
    if sha256(path) != spec.sha256:
        raise ValueError(f"{path} differs from the pinned test object")
    offsets = []
    with path.open("rb") as f:
        while header := f.read(12):
            size, _ = struct.unpack("<QI", header)
            offsets.append((f.tell(), size))
            f.seek(size + 4, 1)
    if len(offsets) != spec.scenes:
        raise ValueError("Unexpected number of trajectories")
    return path, offsets


def _varint(buf, i):
    value = 0
    for shift in range(0, 70, 7):
        if i >= len(buf):
            raise ValueError("Truncated varint")
        b = buf[i]
        i += 1
        value |= (b & 127) << shift
        if b < 128:
            return value, i
    raise ValueError("Invalid varint")


def _fields(buf):
    """Protobuf fields on the SequenceExample paths we use are length delimited."""
    i = 0
    while i < len(buf):
        tag, i = _varint(buf, i)
        length, i = _varint(buf, i)
        if not tag >> 3 or tag & 7 != 2 or i + length > len(buf):
            raise ValueError("Unexpected SequenceExample wire data")
        yield tag >> 3, buf[i:i + length]
        i += length


def _feature(mapping, name):
    for tag, entry in _fields(mapping):
        fields = dict(_fields(entry))
        if tag == 1 and fields[1] == name:
            return fields[2]
    raise ValueError(f"Missing {name!r} feature")


def _bytes(feature):
    [(tag, byte_list)] = _fields(feature)
    [(item, value)] = _fields(byte_list)
    if tag != 1 or item != 1:
        raise ValueError("Expected a bytes_list feature")
    return value


def decode(payload, dim):
    """Validate the full sequence and return translated [302, particle, axis]."""
    spec = SPLITS[dim]
    root = dict(_fields(memoryview(payload)))
    types = np.frombuffer(_bytes(_feature(root[1], b"particle_type")), dtype="<i8")
    if not len(types) or not np.all(types == 6):
        raise ValueError("Expected only sand particles")
    frames = list(_fields(_feature(root[2], b"position")))
    if len(frames) != spec.frames:
        raise ValueError(f"Expected {spec.frames} frames")
    xyz = np.empty((302, len(types), dim), dtype="<f4")
    for i, (tag, entry) in enumerate(frames):
        chunk = _bytes(entry)
        if tag != 1 or len(chunk) != len(types) * dim * 4:
            raise ValueError("Invalid position frame")
        if i < len(xyz):
            xyz[i] = np.frombuffer(chunk, dtype="<f4").reshape(len(types), dim)
    if not np.all(np.isfinite(xyz)):
        raise ValueError("Non-finite reference")
    xyz -= np.float32(spec.lower)
    return xyz


def read_scene(path, offset, dim):
    start, size = offset
    with path.open("rb") as f:
        f.seek(start)
        payload = f.read(size)
    if len(payload) != size:
        raise ValueError("Truncated trajectory")
    return decode(payload, dim)
