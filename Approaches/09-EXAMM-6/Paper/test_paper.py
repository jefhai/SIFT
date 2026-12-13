"""Offline tests. Pass --data DIR to also verify every official test sequence."""
import argparse
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from compare import PAPER, rollout_target
from evaluate import predict, score_scene, stats
from metrics import metrics, rmse
from records import SPLITS, check_sizes, decode, index_test, read_scene


def _var(n):
    return bytes([(n & 127) | 128]) + _var(n >> 7) if n > 127 else bytes([n])


def _message(field, payload):
    return _var(field * 8 + 2) + _var(len(payload)) + payload


def _bytes_feature(payload):
    return _message(1, _message(1, payload))


def _entry(key, value):
    return _message(1, _message(1, key) + _message(2, value))


def example(dim, material=6):
    raw = np.arange(SPLITS[dim].frames * 2 * dim, dtype="<f4").reshape(-1, 2, dim) / 5000
    header = _entry(b"particle_type", _bytes_feature(struct.pack("<qq", material, 6)))
    frames = b"".join(_message(1, _bytes_feature(x.tobytes())) for x in raw)
    return _message(1, header) + _message(2, _entry(b"position", frames)), raw


class Tests(unittest.TestCase):
    def test_sequence_example(self):
        for dim in (2, 3):
            record, cells = example(dim)
            x = decode(record, dim)
            self.assertEqual(x.dtype, np.float32)
            np.testing.assert_array_equal(x, cells[:302] - np.float32(SPLITS[dim].lower))
            with self.assertRaises(ValueError):
                decode(record[:-1], dim)
            with self.assertRaises(ValueError):
                decode(example(dim, material=2)[0], dim)

    def test_equations(self):
        # Translate particle 2 by (3,4) relative to its reference endpoint.
        base = np.zeros((2, 2, 2), dtype=float)
        base[1, 1] = [1, 2]
        sim = base.copy()
        sim[1, 1] = [4, 6]
        result = metrics(sim, base)
        self.assertAlmostEqual(result["final"], np.sqrt(25 / 2))
        self.assertAlmostEqual(result["roll_avg"], np.sqrt(25 / 2) / 2)
        self.assertAlmostEqual(result["roll_future"], np.sqrt(25 / 2))
        self.assertAlmostEqual(result["deposit"], 7 / 0.8)
        self.assertAlmostEqual(result["ke_peak_ratio"], 52 / 5)
        self.assertAlmostEqual(result["ke_mae"], 52 / 5 - 1)

    def test_3d_vector_norm_and_reference_peak(self):
        gt = np.array([[[0, 0, 0]], [[0, 0, 2]], [[0, 0, 3]]], dtype="<f4")
        pred = gt.copy()
        pred[1, 0, 2] = 1
        curves = {}
        result = metrics(pred, gt, curves)
        self.assertNotIn("deposit", result)
        self.assertAlmostEqual(result["roll_avg"], 1 / 3)
        np.testing.assert_array_equal(curves["ke_ref"], [1, 0.25])
        np.testing.assert_array_equal(curves["ke_sim"], [0.25, 1])

    def test_invalid_predictions(self):
        gt = np.zeros((2, 2, 3))
        for i, val in [(0, 2), (1, np.inf), (1, np.nan)]:
            bad = gt.copy()
            bad[i, 0, 0] = val
            with self.assertRaises(ValueError):
                rmse(bad, gt)
        with self.assertRaises(ValueError):
            metrics(gt, gt)

    def test_resets_and_horizon(self):
        x = np.zeros((302, 2, 2), dtype="<f4")
        x[:, :, 1] = np.arange(302).reshape(-1, 1)
        for horizon in (300, 20):
            starts = iter(range(0, 300, horizon))

            def frozen(seed, steps):
                self.assertEqual(steps, horizon)
                start = next(starts)
                np.testing.assert_array_equal(seed, x[start:start + 2])
                return np.repeat(seed[-1:], steps + 1, axis=0), 1.0

            result, curves = score_scene(x, frozen, horizon == 20)
            self.assertEqual(result["process_wall_s"], 300 // horizon)
            self.assertEqual(result["short_avg" if horizon == 20 else "roll_future"],
                             (horizon + 1) / 2)
            np.testing.assert_array_equal(curves["rmse"], np.arange(300) % horizon + 1)
            self.assertIsNone(next(starts, None))

    def test_binary_contract(self):
        seed = np.arange(12, dtype="<f4").reshape(2, 2, 3)

        def stub(argv, **kwargs):
            self.assertEqual(argv[3], "20")
            data = Path(argv[1]).read_bytes()
            self.assertEqual(data, struct.pack("<II", 2, 3) + seed.tobytes())
            Path(argv[2]).write_bytes(seed[1].tobytes() * 21)
            return subprocess.CompletedProcess(argv, 0)

        with tempfile.TemporaryDirectory() as tmp:
            with patch("evaluate.subprocess.run", stub):
                pred, _ = predict("stub", Path(tmp), seed, 20)
                np.testing.assert_array_equal(pred, np.repeat(seed[1:], 21, axis=0))
            # The previous successful output must never be reused.
            with patch("evaluate.subprocess.run", return_value=subprocess.CompletedProcess([], 0)):
                with self.assertRaises(ValueError):
                    predict("stub", Path(tmp), seed, 20)

    def test_scene_weighting(self):
        self.assertEqual(stats([1, 3])["mean"], 2.0)
        self.assertEqual(stats([1, 3])["std_population"], 1.0)

    def test_public_2d_convention(self):
        rng = np.random.default_rng(51)
        ref, pred = rng.random((2, 301, 17, 2), dtype=np.float32)
        pred[0] = ref[0]
        e = np.linalg.norm(pred - ref, axis=-1)
        curve = np.sqrt(np.mean(e * e, axis=-1))
        result = metrics(pred, ref)
        self.assertAlmostEqual(result["roll_avg"], float(curve.mean()), places=6)
        self.assertAlmostEqual(result["roll_future"], float(curve[1:].mean()), places=6)
        self.assertAlmostEqual(result["roll_avg"] * 301, result["roll_future"] * 300, places=4)

    def test_reference_rounding(self):
        for name, threshold in [("Sand", 0.06531), ("Sand-3D", 0.06923)]:
            ref = PAPER[name]["mean"]["roll_avg"]
            self.assertEqual(rollout_target(threshold, ref)["status"], "rounding_sensitive")
            self.assertEqual(rollout_target(threshold - 0.0001, ref)["status"], "met")
            self.assertEqual(rollout_target(threshold + 0.0001, ref)["status"], "missed")


def verify(data):
    for dim, spec in SPLITS.items():
        path, offsets = index_test(data, dim)
        sizes = []
        for offset in offsets:
            x = read_scene(path, offset, dim)
            sizes.append(x.shape[1])
            if metrics(x[1:], x[1:])["ke_peak_ratio"] != 1.0:
                raise ValueError("Identity energy check failed")
        check_sizes(dim, sizes)
        print(f"{spec.name}  {len(sizes)} trajectories  {sum(sizes):,} particle IDs  OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--data", type=Path)
    args, other = parser.parse_known_args()
    result = unittest.main(argv=[sys.argv[0], *other], exit=False).result
    if not result.wasSuccessful():
        sys.exit(1)
    if args.data:
        verify(args.data)
