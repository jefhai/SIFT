"""CPU preview worker for the long Sand experiment, independent of the GPU job."""
from pathlib import Path
import argparse
import base64
import json
import os
import re
import struct
import time
import zlib

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np

NAME = re.compile(r"D([23])-(0|[1-9][0-9]*)")
# Indexed colour keeps the entire archive small. The plot follows Viewer.js.
PALETTE = bytes.fromhex("102b31 345158 537477 36b6bc 53cec4 91dabc d0e6af efd491 f6b373 ef8d56")


def atomic(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(.05)


def publish(path, callback, payload):
    body = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    atomic(path, ("window." + callback + "(" + body + ");\n").encode("ascii"))


def chunk(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def png(image):
    # Two 4-bit samples per byte. First byte on each line selects filter 0.
    packed = (image[:, ::2] << 4) | image[:, 1::2]
    scanlines = np.zeros((240, 241), np.uint8)
    scanlines[:, 1:] = packed
    ihdr = struct.pack(">IIBBBBB", 480, 240, 4, 3, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"PLTE", PALETTE)
            + chunk(b"IDAT", zlib.compress(scanlines.tobytes(), 5)) + chunk(b"IEND", b""))


def project(d, p):
    x, y, z = p.T
    if d == 2:
        u, v, depth = 79.5 + 111*(x-.5), 59.5 - 111*(y-.5), z
    else:
        c, s = np.cos(.53), np.sin(.53)
        depth = (x-.5)*s + (z-.5)*c
        u = 79.5 + 81*((x-.5)*c - (z-.5)*s)
        v = 59.5 + 69*(.5-y + .42*depth)
    return np.rint(u).astype(int), np.rint(v).astype(int), depth


def box(d):
    image = np.zeros((120, 160), np.uint8)
    for bit in range(d):
        for corner in range(1 << d):
            if corner & (1 << bit):
                continue
            edge = np.tile([(corner >> i) & 1 for i in range(3)], (200, 1)).astype(float)
            edge[:, bit] = np.linspace(0, 1, 200)
            u, v, _ = project(d, edge)
            image[v, u] = 1 if corner & 2 else 2
    return image


def normalize(d, xyz):
    return np.clip(xyz / (.8 if d == 2 else .6), 0, 1)


def frames(d, seq, colours):
    sheet = np.tile(box(d), (1, 3))
    for j, t in enumerate((20, 40, 60)):
        u, v, depth = project(d, normalize(d, seq[t]))
        order = np.argsort(depth, kind="stable") if d == 3 else np.arange(len(depth))
        sheet[v[order], j*160 + u[order]] = colours[order]
    return sheet


def save_clip(directory, key, d, xyz):
    p = np.rint(normalize(d, xyz)*1023).astype("<u4")
    raw = p[:, :, 0] | (p[:, :, 1] << 10) | (p[:, :, 2] << 20)
    payload = base64.b64encode(raw.astype("<u4").tobytes()).decode("ascii")
    publish(directory / (key + ".js"), "siftClip", dict(key=key, count=raw.shape[1], packed=payload))


def reference(root, d):
    path = root / "valid" / f"D{d}-1.bin"
    dim, scene, n, t = map(int, np.fromfile(path, "<u4", count=4))
    if dim != d or scene != 1 or t != 302 or n != (1791 if d == 2 else 11614):
        raise ValueError(f"Unexpected source {path}")
    xyz = np.memmap(path, "<f4", "r", offset=16, shape=(t, n, 4))
    ids = np.arange(n) if d == 2 else np.arange(1900)*n//1900
    ref = xyz[1::5, ids, :3].copy()
    ref[:, :, :d] -= .1 if d == 2 else .2
    if not np.isfinite(ref).all():
        raise ValueError("Invalid reference coordinates")
    colours = 3 + np.minimum(6, (normalize(d, ref[0, :, 1])*7).astype(np.uint8))
    return ref, colours, frames(d, ref, colours)


def image_path(page, d, g):
    return page / "Images" / f"D{d}" / str(g//1000) / f"{g}.png"


def latest_image(page, d):
    root = page / "Images" / f"D{d}"
    folders = sorted((int(p.name) for p in root.glob("*") if p.name.isdecimal()), reverse=True)
    for folder in folders:
        ids = [int(p.stem) for p in (root / str(folder)).glob("*.png") if p.stem.isdecimal()]
        if ids:
            return max(ids)
    return -1


def worker(root, queue, page):
    queue.mkdir(parents=True, exist_ok=True)
    dest = page / "Previews"
    refs = {}
    index = {"kind": "recorded", "frames": 61, "images": {}}
    for d in (2, 3):
        refs[d] = reference(root, d)
        save_clip(dest, f"D{d}-ref", d, refs[d][0])
        index["images"][str(d)] = latest_image(page, d)
        # Recover only completed pairs of JS and PNG files after interruption.
        index[str(d)] = sorted(
            int(m[2]) for file in dest.glob(f"D{d}-*.js")
            if (m := NAME.fullmatch(file.stem)) and image_path(page, d, int(m[2])).is_file()
        )

    def prune(d):
        previous = index[str(d)]
        latest = previous[-8:]
        retained = [g for g in previous if g == 0 or g in latest or (queue / f"D{d}-{g}.keep").is_file()]
        index[str(d)] = retained
        publish(page / "Clips.js", "siftIndex", index)
        for g in set(previous) - set(retained):
            old = dest / f"D{d}-{g}.js"
            try:
                old.unlink(missing_ok=True)
            except PermissionError:
                pass  # An open browser may briefly hold a file. Recover at restart.

    for d in (2, 3):
        prune(d)
    warned = set()
    while True:
        finished = (queue / "done").exists()
        pending = [(int(m[2]), int(m[1]), f) for f in queue.glob("D*-*.raw")
                   if (m := NAME.fullmatch(f.stem))]
        failed = set()
        for g, d, path in sorted(pending):
            try:
                ref, colours, top = refs[d]
                raw = np.fromfile(path, dtype="<f4").reshape(60, ref.shape[1], 3)
                if not np.isfinite(raw).all():
                    raise ValueError("Nonfinite prediction")
                seq = np.concatenate([ref[:1], raw])
                atomic(image_path(page, d, g), png(np.vstack([top, frames(d, seq, colours)])))
                save_clip(dest, path.stem, d, seq)
                index[str(d)] = sorted(set(index[str(d)]) | {g})
                index["images"][str(d)] = max(g, index["images"][str(d)])
                prune(d)
                path.unlink()
            except (OSError, ValueError) as error:
                if path not in warned:
                    print(f"Preview pending: {path.name} ({error})", flush=True)
                failed.add(path)
        warned = failed
        if finished:
            if failed:
                raise RuntimeError("Incomplete captures remain in the queue")
            break
        time.sleep(.5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("valid_root", "queue", "page"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    worker(args.valid_root, args.queue, args.page)
