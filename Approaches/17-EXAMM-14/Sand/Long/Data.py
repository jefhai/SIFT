"""Restartable lossless GNS Sand training cache. No validation/test payloads.

Data.py CACHE SEEDS --seed-only imports verified training prefixes offline.
Data.py CACHE SEEDS adds the rest of the two pinned training objects.
Each .s14 file is a JSON header followed by a compressed coordinate stream.
"""
import argparse
import csv
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import time
from urllib.request import Request, urlopen
import zlib

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / '16-EXAMM-13' / 'Table5'))
from Inputs import extract, sha256

with (HERE.parents[1] / 'Data' / 'manifest.csv').open(encoding='ascii', newline='') as f:
    SEEDS = {(int(r['dim']), int(r['scene'])): r for r in csv.DictReader(f) if r['split'] == 'train'}

LIMIT = 32_000_000_000
RESERVE = 8_000_000_000
RATE = 8_000_000
COUNT = 1000
FRAMES = 302
BASE = 'https://storage.googleapis.com/learning-to-simulate-complex-physics/Datasets/'
URL = {2: BASE+'Sand/train.tfrecord', 3: BASE+'Sand-3D/train.tfrecord'}


def crc_table():
    # Reflected Castagnoli polynomial. Row k appends k zero bytes.
    t = np.arange(256, dtype=np.uint32)
    for _ in range(8):
        t = (t >> 1) ^ ((t & 1) * np.uint32(0x82F63B78))
    rows = [t]
    for _ in range(255):
        last = rows[-1]
        rows.append((last >> 8) ^ t[last & 255])
    return np.stack(rows)


CRC = crc_table()
BYTE = CRC[0].tolist()
SHIFT = [r.tolist() for r in CRC[-4:][::-1]]
INDEX = np.arange(255, -1, -1)


def crc32c(payload):
    # Compute independent 256-byte block remainders in bounded NumPy batches.
    view = memoryview(payload)
    size = len(view) // 256 * 256
    c = 0xffffffff
    a, b, d, e = SHIFT
    for start in range(0, size, 1 << 20):
        data = np.frombuffer(view[start:min(start+(1 << 20), size)], 'u1').reshape(-1, 256)
        folded = np.bitwise_xor.reduce(CRC[INDEX, data], axis=1)
        for v in folded.tolist():
            c = a[c & 255] ^ b[(c >> 8) & 255] ^ d[(c >> 16) & 255] ^ e[c >> 24] ^ v
    for v in view[size:]:
        c = (c >> 8) ^ BYTE[(c ^ v) & 255]
    return c ^ 0xffffffff


def check_crc(data, field):
    c = crc32c(data)
    masked = (((c >> 15) | (c << 17)) + 0xa282ead8) & 0xffffffff
    if masked != struct.unpack('<I', field)[0]:
        raise OSError('TFRecord CRC32C mismatch')


def pack(points, dim):
    # Predict float bit patterns with second temporal differences modulo 2^32.
    q = points[:, :, :dim].view('<u4').copy()
    for _ in range(2):
        q[1:] -= q[:-1]
    zig = (q << 1) ^ (q.view('<i4') >> 31).view('<u4')
    return zlib.compress(zig.view('u1').reshape(-1, 4).T.copy(), 1)


def unpack(blob, dim, n):
    expected = FRAMES * n * dim * 4
    dec = zlib.decompressobj()
    raw = dec.decompress(blob, expected+1)
    if len(raw) != expected or not dec.eof or dec.unused_data:
        raise ValueError('Invalid compressed trajectory')
    z = np.frombuffer(raw, 'u1').reshape(4, -1).T.copy().view('<u4').reshape(FRAMES, n, dim)
    q = (z >> 1) ^ (-(z & 1))
    for _ in range(2):
        np.cumsum(q, axis=0, dtype='<u4', out=q)
    output = np.zeros((FRAMES, n, 4), dtype='<u4')
    output[:, :, :dim] = q
    return output


def archive(cache, dim, i):
    if dim not in URL or not 1 <= i <= COUNT:
        raise ValueError('Invalid scene')
    return Path(cache) / f'D{dim}-{i:04d}.s14'


def available(cache, dim):
    """Number of contiguous committed records available to training."""
    if dim not in URL:
        raise ValueError('Unknown split')
    try:
        return int((Path(cache) / f'D{dim}.count').read_text(encoding='ascii'))
    except FileNotFoundError:
        return 0


def publish(cache, dim, i):
    path = Path(cache) / f'D{dim}.count'
    tmp = path.with_suffix('.new')
    tmp.write_text(str(i)+'\n', encoding='ascii')
    for attempt in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(.05)


def metadata(f, dim, i):
    info = json.loads(f.readline(4096))
    if (info['dim'], info['scene'], info['generation']) != (dim, i, SEEDS[dim, 1]['generation']):
        raise ValueError('Training cache provenance mismatch')
    if not (0 < info['particles'] < 20000 and 0 < info['length'] <= 100_000_000):
        raise ValueError('Invalid dimensions or record size')
    return info


def _decoded(cache, dim, id):
    with archive(cache, dim, id).open('rb') as f:
        info = metadata(f, dim, id)
        n = info['particles']
        body = f.read(100_000_001)
    if hashlib.sha256(body).hexdigest() != info['packed_sha256']:
        raise ValueError('Compressed data hash mismatch')
    header = struct.pack('<4I', dim, id, n, FRAMES)
    points = unpack(body, dim, n)
    digest = hashlib.sha256(header)
    digest.update(points)
    if digest.hexdigest() != info['sha256']:
        raise ValueError('Decoded binary hash mismatch')
    return header, points


def binary(cache, dim, id):
    """Return the verified Table 5 binary directly in memory."""
    header, points = _decoded(cache, dim, id)
    return b''.join((header, memoryview(points).cast('B')))


def materialize(cache, dim, id, output_path):
    """Atomically write one Table 5 input with exact original float32 bits."""
    header, points = _decoded(cache, dim, id)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f'.{os.getpid()}.writing')
    with tmp.open('wb') as f:
        f.write(header)
        points.tofile(f)
    os.replace(tmp, path)
    return path


def commit(cache, total, dim, i, points, offset, length, source_hash):
    target = archive(cache, dim, i)
    n = points.shape[1]
    if points.shape != (FRAMES, n, 4) or not 0 < n < 20000:
        raise ValueError('Unexpected point array')
    digest = hashlib.sha256(struct.pack('<4I', dim, i, n, FRAMES))
    digest.update(points)
    blob = pack(points, dim)
    info = dict(dim=dim, scene=i, particles=n, generation=SEEDS[dim, 1]['generation'],
                url=URL[dim], offset=offset, length=length, record_sha256=source_hash,
                packed_sha256=hashlib.sha256(blob).hexdigest(), sha256=digest.hexdigest())
    header = (json.dumps(info, separators=(',', ':'))+'\n').encode('ascii')
    size = len(header) + len(blob)
    if total + size > LIMIT or shutil.disk_usage(cache).free - size < RESERVE:
        raise RuntimeError('Cache storage budget reached. Existing records remain available.')
    tmp = target.with_suffix('.partial')
    with tmp.open('wb') as f:
        f.write(header)
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, target)
    publish(cache, dim, i)
    if i == 1 or i % 10 == 0:
        print(f'D{dim} training scenes {i}/{COUNT}, total packed {total+size:,} bytes', flush=True)
    return total+size


def resume(cache, dim):
    offset = 0
    count = 0
    for i in range(1, COUNT+1):
        path = archive(cache, dim, i)
        if not path.exists():
            break
        with path.open('rb') as f:
            info = metadata(f, dim, i)
            if info['offset'] != offset:
                raise ValueError(f'Discontinuous cache at {path}')
        count = i
        offset += info['length']
    publish(cache, dim, count)
    return count, offset


def seed(cache, seeds, total):
    for dim in URL:
        count, offset = resume(cache, dim)
        while (dim, count+1) in SEEDS:
            count += 1
            row = SEEDS[dim, count]
            path = seeds / row['file']
            if row['url'] != URL[dim] or int(row['offset']) != offset or sha256(path) != row['sha256']:
                raise ValueError(f'Bad seed {path}')
            points = np.memmap(path, '<f4', mode='r', offset=16, shape=(FRAMES, int(row['particles']), 4))
            length = int(row['length'])
            total = commit(cache, total, dim, count, points, offset, length, row['record_sha256'])
            offset += length
    return total



class Reader:
    """One pinned object. Commit one whole CRC-checked record at a time."""
    def __init__(self, cache, dim):
        self.dim = dim
        self.count, self.offset = resume(cache, dim)
        self.stream = None
        self.remaining = 0
        self.total = None
        self.failures = 0
        self.retry_at = 0

    def close(self):
        if self.stream:
            self.stream.close()
        self.stream = None
        self.remaining = 0

    def open(self):
        self.close()
        start = self.offset
        req = Request(URL[self.dim], headers={'Range': f'bytes={start}-{start+512_000_000-1}',
                                               'Accept-Encoding': 'identity'})
        self.stream = urlopen(req, timeout=90)
        h = self.stream.headers
        version = h.get('x-goog-generation')
        if version != SEEDS[self.dim, 1]['generation']:
            raise ValueError('Pinned GCS training generation unavailable')
        field = h.get('Content-Range', '')
        if self.stream.status != 206 or not field.startswith(f'bytes {start}-'):
            raise OSError(f'Unexpected response range {field}')
        end, total = map(int, field.split('-', 1)[1].split('/'))
        if self.total is not None and self.total != total:
            raise ValueError('Object length changed')
        self.total = total
        self.remaining = end+1-start
        self.origin = time.monotonic()
        self.read_count = 0

    def read(self, size):
        body = bytearray(size)
        off = 0
        while off < size:
            amount = min(524288, size-off)
            chunk = self.stream.read(amount)
            if len(chunk) != amount:
                raise EOFError('Truncated training download')
            body[off:off+amount] = chunk
            off += amount
            self.remaining -= amount
            self.read_count += amount
            delay = self.origin + self.read_count/RATE - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        return body

    def fetch(self):
        if self.remaining < 100_000_000 and self.offset+self.remaining != self.total:
            self.open()
        header = self.read(12)
        check_crc(header[:8], header[8:])
        length = struct.unpack_from('<Q', header)[0]
        if not 0 < length <= 100_000_000-16:
            raise ValueError('Record size out of bounds')
        body = self.read(length)
        trailer = self.read(4)
        check_crc(body, trailer)
        if (self.count+1 == COUNT) != (self.offset+length+16 == self.total):
            raise ValueError('Training split length mismatch')
        h = hashlib.sha256(header)
        h.update(body)
        h.update(trailer)
        return extract(body, self.dim), length+16, h.hexdigest()

    def step(self, cache, total):
        try:
            points, length, sha = self.fetch()
        except (OSError, EOFError, HTTPException) as exc:
            self.close()
            self.failures += 1
            if self.failures > 120:
                raise
            delay = min(300, 2**min(self.failures, 9))
            self.retry_at = time.monotonic()+delay
            print(f'D{self.dim} record {self.count+1} retry in {delay}s ({exc})', flush=True)
            return total
        total = commit(cache, total, self.dim, self.count+1, points, self.offset, length, sha)
        self.count += 1
        self.offset += length
        self.failures = 0
        self.retry_at = 0
        if self.count == COUNT:
            self.close()
        return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('seeds', type=Path)
    parser.add_argument('--seed-only', action='store_true')
    args = parser.parse_args()
    cache = args.cache
    cache.mkdir(parents=True, exist_ok=True)
    seeds = args.seeds/'train' if (args.seeds/'train').is_dir() else args.seeds
    total = sum(f.stat().st_size for f in cache.glob('D*-*.s14'))
    total = seed(cache, seeds, total)
    print(f'Imported prefixes, D2={available(cache,2)} D3={available(cache,3)}', flush=True)
    if args.seed_only:
        return
    readers = [Reader(cache, d) for d in (2, 3)]
    try:
        while any(r.count < COUNT for r in readers):
            ready = [r for r in readers if r.count < COUNT and r.retry_at <= time.monotonic()]
            if not ready:
                time.sleep(2)
                continue
            for r in ready:
                total = r.step(cache, total)
    finally:
        for r in readers:
            r.close()
    print(f'Complete. 2,000 training trajectories in {total:,} bytes.', flush=True)


if __name__ == '__main__':
    main()
