"""Independent 3-D DEM training fixtures for EXAMM-17. Requires only NumPy.

Run python bulk.py path/to/bulk.npz. No benchmark files or trajectories are read.
The first eleven features describe one pair immediately before the sampled
interval. The last feature integrates only that pair's normal force / reduced
mass over the next interval, while all contacts evolve together.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np


DT = 1 / 1200
SUBSTEPS = 40
WINDOW = 16
BLOCKS = 6
RHO = 1600
COLUMNS = ['mu_static', 'mu_sliding', 'rolling', 'restitution', 'k_N_per_m',
           'radius_mm', 'other_radius_mm', 'gap_mm', 'approach_m_s',
           'slip_m_s', 'rolling_m_s', 'normal_impulse_per_reduced_mass_m_s']
# The two tuples are grain-grain and grain-boundary material inputs.
FIXTURES = [
    ('001-Translating-pile', 17001, 1.2,
     [.56, .448, .04, .20, 36], [.42, .32, .025, .45, 52]),
    ('002-Sheared-dense-pack', 17002, 1.3,
     [.69, .54, .055, .26, 48], [.74, .58, .05, .23, 44]),
    ('003-Oscillating-piston', 17003, 1.4,
     [.35, .21, .015, .44, 54], [.32, .24, .01, .4, 70]),
    ('004-Oblique-pile-on-rubber', 17004, 1.15,
     [.49, .30, .023, .32, 29], [.85, .70, .08, .05, 14]),
]


def damping_ratio(e):
    """Invert restitution for release at zero normal force, without cohesion."""
    lo, hi = 0., 16.
    for _ in range(56):
        z = (lo + hi) / 2
        if z == 1:
            predicted = math.exp(-2)
        else:
            angle = math.acos(z) if z < 1 else math.acosh(z)
            predicted = math.exp(-2 * z * angle / math.sqrt(abs(1 - z * z)))
        if predicted > e:
            lo = z
        else:
            hi = z
    return (lo + hi) / 2


def dot(a, b):
    return np.einsum('ij,ij->i', a, b)


def norm(v):
    return np.sqrt(dot(v, v))


def fixture(name, seed, r_mm, grains, wall):
    rng = np.random.default_rng(seed)
    pile = 'pile' in name
    rubber = 'rubber' in name
    shear = 'Sheared' in name
    nominal = r_mm / 1000
    # Free piles start as four successively smaller layers, then spread.
    # Confined samples are four full layers beneath a moving lid or piston.
    coords = np.array([(i - (w-1)/2, layer, k - (w-1)/2)
                       for layer in range(4)
                       for w in [7-layer if pile else 5]
                       for i in range(w) for k in range(w)], dtype=np.float64)
    count = len(coords)
    pitch = 2 * nominal + 24e-6
    x = pitch * coords + rng.uniform(-8e-6, 8e-6, coords.shape)
    x[:, 1] += nominal + (1.3e-3 if pile else 30e-6)
    r = nominal * rng.uniform(.88 if pile else .993, 1., count)
    v = rng.normal(0., .008 if pile else .0015, x.shape)
    omega = rng.normal(0., 14. if pile else 1., x.shape)
    if pile:
        v += [.18, -.11, -.12 if rubber else .035]
    m = (4 * np.pi * RHO / 3) * r**3
    im = np.r_[1/m, 0.]
    ii = np.r_[2.5/(m*r**2), 0.]
    h = DT / SUBSTEPS
    # Inward unit normals and signed plane offsets. The reference floor
    # and the shear-box walls belong to these fixtures only.
    normals = np.array([[0, 1, 0], [1, 0, 0], [-1, 0, 0], [0, 0, 1],
                        [0, 0, -1], [0, -1, 0]], dtype=np.float64)
    nplanes = 1 if pile else 6
    side = pitch * 2.5 + .00007
    offset = np.array([0., -side, -side, -side, -side, -(4*pitch + .00005)])
    wall_v = np.zeros_like(normals)
    i, j = np.triu_indices(count, 1)
    npairs = len(i)
    plane = np.repeat(np.arange(nplanes), count)
    # Endpoint count is a zero-mobility sentinel shared by boundary pairs.
    a = np.r_[i, np.tile(np.arange(count), nplanes)]
    b = np.r_[j, np.full(len(plane), count)]
    radius = np.r_[r, 0.]
    ra, rb = radius[a], radius[b]
    rs = ra + rb
    effective_r = np.where(rb == 0, ra, ra*rb/rs)
    inverse_mass = im[a] + im[b]
    inverse_inertia = ii[a] + ii[b]
    wall_pair = b == count
    props = np.where(wall_pair[:, None], wall, grains)
    ratios = np.where(wall_pair, damping_ratio(wall[3]), damping_ratio(grains[3]))
    base = np.sqrt(props[:, 4] / inverse_mass)
    damp = 2 * ratios * base
    vectors = (len(a), 3)
    normal = np.empty(vectors)
    normal[npairs:] = normals[plane]
    gap = np.empty(len(a))
    history = np.zeros(vectors)
    last_n = np.zeros(vectors)
    prev = np.empty(0, dtype=np.intp)
    vel = np.vstack((v, [0., 0., 0.]))
    spin = np.vstack((omega, [0., 0., 0.]))
    accel = np.zeros((count+1, 3))
    alpha = np.zeros_like(accel)
    frame = np.zeros((WINDOW, len(a), len(COLUMNS)))
    frame[:, :, :5] = props
    frame[:, :, 5] = ra * 1000
    frame[:, :, 6] = rb * 1000
    windows = []
    counts = []
    for sample in range(WINDOW * BLOCKS):
        row = frame[sample % WINDOW]
        row[:, 11] = 0.
        for sub in range(SUBSTEPS):
            t = sample*DT + sub*h
            if shear:
                # Gently preload the pack, then keep shearing during unloading.
                angle = 2*math.pi*13*t
                offset[5] = -(4*pitch + .00005) + .00015*(1-math.cos(angle))
                wall_v[5] = [.105*math.sin(angle), -.00015*2*math.pi*13*math.sin(angle), 0.]
            elif not pile:
                angle = 2*math.pi*17*t
                offset[1] = -side + .00024*(1-math.cos(angle))
                wall_v[1, 0] = .00024*2*math.pi*17*math.sin(angle)
                wall_v[0, 2] = .075*math.cos(angle)

            # Exact all-pairs scan. No neighbour truncation or inherited
            # network predictions enter the teacher at any substep.
            delta = x[i] - x[j]
            dist = norm(delta)
            gap[:npairs] = dist - rs[:npairs]
            gap[npairs:] = (normals[:nplanes] @ x.T - offset[:nplanes, None] - r).ravel()
            ids = np.flatnonzero(gap < 0) if sub else np.arange(len(a))
            peers = ids[ids < npairs]
            normal[peers] = delta[peers] / dist[peers, None]
            n = normal[ids]
            av, bv = a[ids], b[ids]
            dv = vel[av] - vel[bv]
            walls = ids[len(peers):] - npairs
            dv[len(peers):] -= wall_v[plane[walls]]
            approach = -dot(dv, n)
            oa, ob = spin[av], spin[bv]
            scale = 1 + np.minimum(gap[ids], 0.) / rs[ids]
            arm_a, arm_b = ra[ids] * scale, rb[ids] * scale
            slip = dv + approach[:, None]*n - np.cross(oa*arm_a[:, None] + ob*arm_b[:, None], n)
            roll = ob - oa
            roll -= dot(roll, n)[:, None] * n
            if sub == 0:
                row[:, 7] = gap*1000
                row[:, 8] = approach
                row[:, 9] = norm(slip)
                row[:, 10] = norm(roll)*effective_r
            load = -gap[ids]*props[ids, 4] + damp[ids]*approach
            active = (gap[ids] < 0) & (load > 0)
            q = ids[active]
            load, n = load[active], n[active]
            slip, roll = slip[active], roll[active]
            ia, ib = a[q], b[q]
            row[q, 11] += h * load * inverse_mass[q]
            # Rotate each stored spring into the new tangent plane. A
            # separation clears that edge's history, even for repeat impacts.
            old, xi = last_n[q], history[q]
            history[prev] = 0.
            last_n[prev] = 0.
            prev = q
            xi -= (n + old)*(dot(xi, n) / np.maximum(1e-12, 1+dot(old, n)))[:, None]
            xi += h*slip
            kt = .45*props[q, 4, None]
            drag = .14*base[q, None]*slip
            tang = -kt*xi - drag
            size = norm(tang)
            slide = size > props[q, 0]*load
            tang[slide] *= (props[q[slide], 1]*load[slide]/size[slide])[:, None]
            xi[slide] = -(tang[slide]+drag[slide])/kt[slide]
            history[q], last_n[q] = xi, n
            limit = props[q, 2]*load*effective_r[q]
            moment = roll*np.minimum(limit / np.maximum(norm(roll), 1e-20),
                                     1/(inverse_inertia[q]*h))[:, None]
            force = n*load[:, None] + tang
            twist = np.cross(tang, n)
            accel.fill(0.)
            alpha.fill(0.)
            np.add.at(accel, ia, force)
            np.subtract.at(accel, ib, force)
            np.add.at(alpha, ia, twist*arm_a[active, None] + moment)
            np.add.at(alpha, ib, twist*arm_b[active, None] - moment)
            vel += h*im[:, None]*accel
            vel[:count, 1] -= 9.81*h
            spin += h*ii[:, None]*alpha
            x += h*vel[:count]
        if (sample+1) % WINDOW == 0:
            live = frame[:, :, 11] > 0
            # Retain uninterrupted pair identities, including onset, release,
            # changes of direction and brief separations within a window.
            keep = (live.sum(axis=0) >= 3) & (frame[:, :, 7].max(axis=0) < 1.2)
            windows.append(frame[:, keep].copy())
            counts.append(int(keep.sum()))
    contacts = np.concatenate(windows, axis=1)
    if not np.isfinite(contacts).all() or contacts.shape[1] == 0:
        raise RuntimeError('Invalid fixture ' + name)
    meta = dict(name=name, split='training', seed=seed, grains=count, max_radius_mm=r_mm,
                grain_material=grains, wall_material=wall, density_kg_m3=RHO, gravity_m_s2=9.81,
                solver_hz=1200*SUBSTEPS, sample_hz=1200, window_samples=WINDOW,
                windows_per_block=counts, wall_windows=int((contacts[0, :, 6] == 0).sum()),
                columns=COLUMNS, generator='../../bulk.py')
    return contacts, meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    start = 0
    parts = []
    for spec in FIXTURES:
        data, meta = fixture(*spec)
        parts.append(data)
        end = start + data.shape[1]
        meta['window_range_half_open'] = [start, end]
        start = end
        folder = Path(__file__).resolve().parent / 'Bulk' / spec[0]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'fixture.json').write_text(json.dumps(meta, indent=2)+'\n', encoding='utf8')
        print(spec[0], data.shape, 'wall windows', meta['wall_windows'], flush=True)
    contacts = np.concatenate(parts, axis=1).astype(np.float32)
    if contacts.shape[1] < 2000:
        raise RuntimeError('Too few qualifying contact windows')
    np.savez(args.output, contacts=contacts)
    print(args.output, contacts.shape, contacts.dtype)


if __name__ == '__main__':
    main()
