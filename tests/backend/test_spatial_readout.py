"""Verify geometry, frozen calibration and matched 004A-R stimuli."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from chimera.neural.spatial_readout import (
    CELL_TYPES, calibrate, probe_direction_map, retinotopic_indices,
    spatial_features, wilson_interval,
)
from chimera.vision.recovery_stimuli import visual_trial


class SpatialReadoutTest(unittest.TestCase):
    def test_retinotopic_join_uses_labels_and_coordinates(self) -> None:
        uv = np.array([[0, 0], [0, 1], [-1, 0]])
        labels = np.repeat(CELL_TYPES, len(uv))
        node_uv = np.tile(uv, (len(CELL_TYPES), 1))
        shuffled = np.random.default_rng(23).permutation(len(labels))
        labels, node_uv = labels[shuffled], node_uv[shuffled]
        indices = retinotopic_indices(labels, node_uv, uv)
        np.testing.assert_array_equal(node_uv[indices], np.broadcast_to(uv, (8, 3, 2)))
        np.testing.assert_array_equal(labels[indices], np.broadcast_to(np.array(CELL_TYPES)[:, None], (8, 3)))
        with self.assertRaisesRegex(ValueError, "lattice"):
            retinotopic_indices(labels[1:], node_uv[1:], uv)

    def test_direction_probes_and_opposing_flow(self) -> None:
        angles = np.arange(0, 360, 90)
        cardinal = np.array([[1., 0.], [0., 1.], [-1., 0.], [0., -1.]])
        vectors, scales, strength = probe_direction_map(1 + 2 * np.eye(4), angles)
        np.testing.assert_allclose(vectors, cardinal, atol=1e-12)
        np.testing.assert_array_equal(scales, np.full(4, 3))
        np.testing.assert_allclose(strength, 1)
        outward = np.eye(4)
        inward = np.roll(outward, 2, axis=0)
        translating = np.zeros_like(outward)
        translating[0, :] = 1
        coherence, moment, growth, _, _ = spatial_features(
            np.array([outward, inward, translating]), cardinal, vectors,
        )
        np.testing.assert_allclose(coherence, [1, -1, 0], atol=1e-12)
        np.testing.assert_allclose(moment, [1, -1, 0], atol=1e-12)
        np.testing.assert_allclose(growth, 0)

    def test_threshold_ties_and_causal_confirmation(self) -> None:
        onset, hold = 4, 3
        negatives = [np.r_[np.zeros(onset), np.full(5, peak)] for peak in [1] * 8 + [2, 2]]
        threshold = calibrate(negatives, .1, onset, hold)
        self.assertFalse(any(threshold.flags(trace).any() for trace in negatives))
        self.assertGreater(threshold.value, 2)
        trial = np.r_[np.zeros(onset), [0., 3., 3., 3., 0.]]
        np.testing.assert_array_equal(np.flatnonzero(threshold.flags(trial)), [onset + 3])
        self.assertAlmostEqual(wilson_interval(0, 8)[1], .3244076)

    def test_registered_controls_share_baseline_and_clock(self) -> None:
        path = Path(__file__).resolve().parents[2] / "docs/milestone-004a-r-protocol.json"
        protocol = json.loads(path.read_text())
        self.assertFalse(set(protocol["calibration_seeds"]) & set(protocol["held_out_seeds"]))
        seed = protocol["calibration_seeds"][0]
        onset = protocol["onset_frame_index"]
        cases = {name: visual_trial(protocol, seed, 0, name) for name in protocol["conditions"]}
        still = cases["stationary"]
        for name, case in cases.items():
            with self.subTest(condition=name):
                np.testing.assert_array_equal(case.rgb[:onset], still.rgb[:onset])
                np.testing.assert_array_equal(case.physics_tick, np.arange(1, 85) * 4)
                self.assertEqual(case.dt_s, 1 / 60)
        self.assertTrue(np.array_equal(still.rgb[0], still.rgb[-1]))
        self.assertFalse(np.array_equal(cases["background_motion"].rgb[0], cases["background_motion"].rgb[-1]))
        replay = visual_trial(protocol, seed, 0, "looming")
        np.testing.assert_array_equal(replay.rgb, cases["looming"].rgb)
