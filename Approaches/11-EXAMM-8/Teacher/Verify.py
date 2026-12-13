"""Check raw panel observations and export only compact evidence and poses."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil

import numpy as np

BED_SHA = '640fe389457d0ea2c9f815ee84b0e6274481dab9f7e498b9f3d4f3a082835ec2'
N = 1850398


def digest(file):
    h = sha256()
    with file.open('rb') as f:
        for chunk in iter(lambda: f.read(2**20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_csv(file):
    with file.open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def write_csv(file, rows):
    with file.open('w', newline='', encoding='utf8') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def audit(root, out, bed, train, case):
    name = case['folder']
    folder = root / name
    n, frames = int(case['grains']), int(case['frames'])
    meta = json.loads((folder / 'input.json').read_text())
    assert (name, case['split'], n, frames, 1/120) == (
        meta['name'], meta['split'], meta['grains'], meta['frames'], meta['dt'])
    assert frames == 145 and 20000 <= n <= 60000
    ids = np.fromfile(folder/'ids.bin', '<u4')
    pos = np.memmap(folder/'particles.bin', dtype='<f4', mode='r').reshape(frames, n, 4)
    valid = np.fromfile(folder/'valid.bin', 'u1').reshape(frames, n)
    poses = np.fromfile(folder/'pose.bin', '<f4').reshape(frames, 5)
    runs = read_csv(folder/'audit.csv')
    assert len(runs) == frames
    assert len(ids) == n and ids.max() < N and (ids[1:] > ids[:-1]).all()
    assert np.array_equal(pos[0], bed[ids]) and np.all(pos[:11] == pos[0])
    assert np.isfinite(pos).all() and np.isfinite(poses).all() and valid.max() == 1
    assert np.all(pos[:, :, 3] == bed[ids, 3])
    # Verify the initially selected IDs independently with the stored rectangle.
    x0, x1, z0, z1 = meta['crop_xz']
    d = np.minimum.reduce([bed[:, 0]-x0, x1-bed[:, 0], bed[:, 2]-z0, z1-bed[:, 2]])
    belongs = np.zeros(N, bool)
    belongs[ids] = True
    # The capture used abs(coord-centre) < halfwidth in float32.
    assert (d[belongs] >= -2e-8).all() and (d[~belongs] <= 2e-8).all()
    # A brute-force check at time zero against omitted IDs in a 5 mm halo.
    halo = bed[(d > -.005) & ~belongs, :3]
    for group in (0, 1):
        candidates = np.flatnonzero(valid[0] == group)
        for idx in candidates[np.linspace(0, len(candidates)-1, 64, dtype=int)]:
            delta = halo - pos[0, idx, :3]
            assert (np.sum(delta*delta, axis=1).min() >= np.float32(.004)**2) == bool(group)
    shared_ids = np.isin(ids, train)
    if case['split'] == 'train':
        shared_ids[:] = False
    ever_moved = np.zeros(n, bool)
    for j, row in enumerate(runs):
        p = pos[j]
        delta = p[:, :3]-pos[0, :, :3]
        moved = np.sum(delta*delta, axis=1) > np.float32(1e-6)
        ever_moved |= moved
        assert int(row['frame']) == j and int(row['valid']) == valid[j].sum()
        assert int(row['above55']) == (p[:, 1] > .055).sum()
        assert int(row['above70']) == (p[:, 1] > .070).sum()
        assert int(row['moved_1mm']) == moved.sum()
    peak = max(int(row['above55']) for row in runs)
    assert peak > int(runs[-1]['above55']) and ever_moved.any()
    # Positive bottom clearance throughout, including the interpolated ticks.
    ticks = np.arange((frames-1)*4+1) / 4
    y = np.interp(ticks, np.arange(frames), poses[:, 1])
    pitch = np.interp(ticks, np.arange(frames), poses[:, 3])
    clearance = min((y + cy*np.cos(pitch)-cz*np.sin(pitch)
                     - hy*np.abs(np.cos(pitch))-hz*np.abs(np.sin(pitch))).min()
                    for _,cy,cz,_,hy,hz in meta['boxes'])
    assert clearance > .003
    speed = np.diff(poses[:, 1]).max()*120
    dest = out / name
    dest.mkdir()
    for file in ['input.json','audit.csv']:
        shutil.copyfile(folder/file, dest/file)
    # Nine decimal significant digits round-trip input float32 values.
    np.savetxt(dest/'pose.csv', poses, delimiter=',', header='x,y,z,pitch,yaw',
               comments='', fmt='%.9g')
    assert np.array_equal(np.loadtxt(dest/'pose.csv', dtype='<f4', delimiter=',', skiprows=1), poses)
    result = dict(**case, valid_observations=int(valid.sum()), valid_pct=round(100*valid.mean(), 4),
                  panel_clearance_mm=round(float(1000*clearance), 4), lift_mps=round(float(speed), 5),
                  peak_above55=peak, end_above55=int(runs[-1]['above55']),
                  ever_moved_1mm=int(ever_moved.sum()), heldout_ids_seen_in_train=int(shared_ids.sum()),
                  heldout_moved_ids_seen_in_train=int((shared_ids & ever_moved).sum()))
    for file in ['particles','ids','pose','valid']:
        result[file+'_sha256'] = digest(folder/(file+'.bin'))
    return result


def main(args):
    if not __debug__:
        raise ValueError('Run without Python optimization flags to enable assertions')
    assert digest(args.bed) == BED_SHA
    bed = np.fromfile(args.bed, '<f4').reshape(N, 4)
    cases = read_csv(args.data/'manifest.csv')
    assert [c['split'] for c in cases] == ['train']*6 + ['valid']*2 + ['test']*2
    training = np.concatenate([np.fromfile(args.data/c['folder']/'ids.bin', '<u4') for c in cases[:6]])
    args.out.mkdir(parents=True, exist_ok=False)
    rows = []
    for case in cases:
        result = audit(args.data, args.out, bed, training, case)
        rows.append(result)
        print(case['folder'], result['valid_pct'], flush=True)
    write_csv(args.out/'manifest.csv', rows)
    print('PASS', sum(r['valid_observations'] for r in rows), 'valid particle observations')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--bed', type=Path, required=True)
    main(p.parse_args())
