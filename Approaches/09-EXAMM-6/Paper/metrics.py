"""TRACE v2 Eqs. 33–35 in dataset coordinates. Axis zero is time."""
import numpy as np


def rmse(pred, gt):
    if gt.shape != pred.shape or gt.ndim != 3 or len(gt) < 2 or gt.shape[-1] not in (2, 3):
        raise ValueError("Expected matching [seed + horizon, particles, 2 or 3] arrays")
    if not np.array_equal(pred[0], gt[0]):
        raise ValueError("Frame zero must be the unchanged second seed state")
    # Sum the vector components before taking the mean over particles.
    with np.errstate(over="raise", invalid="raise"):
        delta = pred - gt
        np.square(delta, out=delta)
        result = np.sqrt(delta.sum(-1).mean(-1))
    if not np.all(np.isfinite(result)):
        raise ValueError("Non-finite positions")
    return result


def _energy(pos):
    # One tick per recorded frame. Conversion to seconds cancels in the ratio.
    velocity = np.diff(pos, axis=0)
    np.square(velocity, out=velocity)
    return velocity.sum((1, 2), dtype=np.float64) * 0.5


def metrics(pred, gt, curves=None):
    e = rmse(pred, gt)
    # The public 2D scorer includes the zero-error starting state.
    values = dict(roll_avg=float(e.mean()), roll_future=float(e[1:].mean()),
                  final=float(e[-1]))
    if gt.shape[-1] == 2:
        height = abs(pred[-1, :, 1].max() - gt[-1, :, 1].max())
        width = abs(np.ptp(pred[-1, :, 0]) - np.ptp(gt[-1, :, 0]))
        values["deposit"] = float((height + width) / 0.8)
    ref = _energy(gt)
    peak = ref.max()
    if peak <= 0:
        raise ValueError("Zero reference energy makes the KE ratio undefined")
    ref /= peak
    sim = _energy(pred) / peak
    if not np.all(np.isfinite(sim)):
        raise ValueError("Non-finite kinetic energy")
    values.update(ke_peak_ratio=float(sim.max()), ke_mae=float(np.abs(sim - ref).mean()))
    if curves is not None:
        curves.update(rmse=e[1:], ke_sim=sim, ke_ref=ref)
    return values


def short_metrics(errors, curves=None):
    """One row of errors per independently initialized 20-step window."""
    if errors.shape != (15, 21) or errors[:, 0].any() or not np.isfinite(errors).all():
        raise ValueError("Need fifteen complete windows of twenty steps plus seeds")
    future = errors[:, 1:].reshape(-1)
    if curves is not None:
        curves["rmse"] = future
    return dict(short_avg=float(future.mean()), short_with_seed=float(errors.mean()))
