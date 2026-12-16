"""Shared EXAMM-17 heap metrics in SI input units. See README for interpretation."""
import math
import numpy as np


def ballistic_center(batches):
    points = np.asarray([grain for batch in batches for grain in batch], np.float64)
    vy = points[:, 5]
    t = (vy + np.sqrt(vy**2 + 19.62 * (points[:, 1] + .006 - points[:, 3]))) / 9.81
    return tuple((points[:, [0, 2]] + t[:, None] * points[:, [4, 6]]).mean(axis=0))


def stats(p, v, q, center, previous=None):
    """p Nx4 (xyz,r), v Nx3 m/s, q Nx3 (omega*r) m/s, fixed (x,z) origin.
    previous contains the same IDs one second earlier in the same order.
    Returns mm, mm/s, degrees, joules. Unavailable values are None.
    """
    p, v, q = (np.asarray(a, np.float64) for a in (p, v, q))
    n = len(p)
    if not n or p.shape != (n, 4) or v.shape != (n, 3) or q.shape != (n, 3):
        raise ValueError('Expected positions with radius and two three-component velocities')
    if not all(np.isfinite(a).all() for a in (p, v, q)) or (p[:, 3] <= 0).any():
        raise ValueError('Invalid grain state')
    x, y, z, r = p.T
    radius = np.hypot(x - center[0], z - center[1]) * 1000
    height = (y + r + .006) * 1000
    horiz = np.hypot(v[:, 0], v[:, 2]) * 1000
    quant = lambda x, f: float(np.sort(x)[math.floor((len(x) - 1) * f)])
    r90 = quant(radius, .9)
    profile = []
    for lo in range(4, 64, 4):
        if lo + 4 > r90:
            break
        sample = height[(radius >= lo) & (radius < lo + 4)]
        if len(sample) >= 12:
            profile.append((lo + 2, quant(sample, .95)))
    angle = r2 = creep = None
    if len(profile) >= 4:
        a, b = np.array(profile).T
        a -= a.mean()
        b -= b.mean()
        slope = (a @ b) / (a @ a)
        angle = math.degrees(math.atan(-slope))
        if (b @ b) > 1e-14:
            r2 = float((a @ b)**2 / ((a @ a) * (b @ b)))
    if previous is not None:
        previous = np.asarray(previous, np.float64)
        if previous.shape not in [(n, 3), (n, 4)] or not np.isfinite(previous).all():
            raise ValueError('Invalid previous snapshot')
        creep = 1000 * math.sqrt(np.square(p[:, :3] - previous[:, :3]).sum(axis=1).mean())
    m = 1600 * (4 * math.pi / 3) * r**3
    t = (v*v).sum(axis=1)
    energy = float(.5 * (m * (t + .4 * (q*q).sum(axis=1))).sum())
    return dict(within50=int(sum(radius < 50)), offFloor=int(sum(y + .006 - r > .0001)),
                r50=quant(radius,.5), r90=r90, top99=quant(height,.99),
                vh50=quant(horiz,.5), vh90=quant(horiz,.9), rest=int(sum(horiz < 1)),
                angle=angle, r2=r2, rms=1000 * math.sqrt(t.mean()), energy=energy,
                creep=creep, n=n)

