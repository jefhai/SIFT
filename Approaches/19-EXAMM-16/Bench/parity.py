"""Compare the shipped friction HLSL with the frozen CPU PyTorch response."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TRAIN = HERE.parent / 'Train'
sys.path.insert(0, str(TRAIN))
from fit import Response, trajectory, torch, np
from contacts import fixture, simulate, materials, DT


@torch.no_grad()
def reference(net, x, forced):
    v, q = x[0, :, 8] - x[0, :, 7], x[0, :, 9]
    h = x.new_zeros((len(v), 4))
    rows = []
    for f in x:
        v = v + f[:, 7]
        if forced:
            v, q = f[:, 8], f[:, 9]
        v, q, h = net(f, v, q, h)
        rows.append(torch.cat((v[:, None], q[:, None], h), -1))
    y = torch.stack(rows)
    torch.testing.assert_close(y[..., :2], trajectory(net, x, int(forced)), rtol=0, atol=0)
    return y.numpy()


def inputs(x):
    # Match the teacher's physical radii and reverse the depth normalization.
    wall, _, r, other = fixture(16033, 30, 48)[:4]
    inv = 1 / r**3 + np.where(wall, 0, 1 / other**3)
    wall, r, other, inv = [np.repeat(v, len(materials('test'))) for v in (wall, r, other, inv)]
    assert np.array_equal(wall, x[0, :, 4])
    gpu = np.zeros_like(x)
    gpu[..., :4] = x[..., :4]
    gpu[..., 4] = r
    gpu[..., 5] = np.where(wall, 0, other)
    gpu[..., 6] = -x[..., 5] / inv
    gpu[..., 7:11] = x[..., 6:10]
    return gpu


def main():
    args = argparse.ArgumentParser()
    args.add_argument('folder', type=Path, help='Directory containing Parity.exe and scratch files')
    folder = args.parse_args().folder.resolve()
    checkpoint = (TRAIN / 'weights.json').read_bytes()
    weights = json.loads(checkpoint)
    net = Response(len(weights['input.bias']))
    net.load_state_dict({k: torch.tensor(v) for k, v in weights.items()})
    net.eval()
    print('weights SHA256', hashlib.sha256(checkpoint).hexdigest(), flush=True)
    x = simulate('test', 30)
    assert x.shape == (48, 330, 12)
    inputs(x).tofile(folder / 'input.bin')
    subprocess.run([folder / 'Parity.exe', folder / 'input.bin', folder / 'output.bin'],
                   cwd=HERE.parent, check=True)
    gpu = np.fromfile(folder / 'output.bin', dtype=np.float32).reshape(2, 48, 330, 8)
    if not np.isfinite(gpu).all():
        raise ValueError('GPU returned nonfinite values')
    records = []
    for mode, data in zip(('forced', 'rollout'), gpu):
        py = reference(net, torch.from_numpy(x), mode == 'forced')
        error = np.concatenate([data[..., :2], data[..., 4:]], -1).astype('float64') - py
        for label, mask in [('wall', x[0, :, 4] == 1), ('pair', x[0, :, 4] == 0),
                            ('all', np.ones(330, dtype=bool))]:
            e = error[:, mask]
            rms = np.sqrt(np.mean(e**2, axis=(0, 1)))
            rec = dict(mode=mode, contact=label, cases=int(mask.sum()),
                       speed_rmse_mm_s=1000*rms[0], spin_surface_rmse_mm_s=1000*rms[1],
                       peak_speed_mm_s=1000*np.max(abs(e[..., 0])),
                       peak_spin_surface_mm_s=1000*np.max(abs(e[..., 1])),
                       peak_position_mm=1000*DT*np.max(abs(e[..., 0].cumsum(0))),
                       peak_h=np.max(abs(e[..., 2:])), peak_peer_h=np.max(data[:, mask, 2]),
                       peak_off_axis=np.max(data[:, mask, 3]))
            records.append(rec)
            print(' '.join(f'{k}={v}' for k, v in rec.items()))
    with (folder / 'parity.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
    for row in records:
        if (max(row['peak_speed_mm_s'], row['peak_spin_surface_mm_s']) > .1 or
                row['peak_position_mm'] > .01 or row['peak_h'] > .002 or
                row['peak_peer_h'] > .002 or row['peak_off_axis'] > 1e-6):
            raise ValueError(f'Parity tolerance exceeded: {row}')
    print('PASS: D3D11 and PyTorch agree on 330 x 48 contact histories in both modes')


if __name__ == '__main__':
    main()
