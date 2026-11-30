"""Integration tests requiring the isolated Flyvis environment and official weights."""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

import numpy as np

from chimera.neural.experiment import run_experiment
from chimera.neural.inference import API_VERSION, ARCHIVE, DEFAULT_DATA_DIR, FlyvisInference
from chimera.neural.stimuli import DT_S, FRAME_COUNT


class FlyvisIntegrationTest(unittest.TestCase):
    """Validate actual pretrained responses and their exported metadata."""

    @classmethod
    def setUpClass(cls) -> None:
        """Run the three real stimuli once and retain the saved arrays for assertions."""
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.output = Path(directory.name)
        cls.data = Path(os.environ.get("FLYVIS_ROOT_DIR", DEFAULT_DATA_DIR))
        cls.report = run_experiment(cls.data, cls.output)
        with np.load(cls.output / "responses.npz", allow_pickle=False) as saved:
            cls.arrays = dict(saved)

    def test_output_shape_finiteness_and_node_mapping(self) -> None:
        """The official model produces finite activity for every node and time step."""
        self.assertEqual(self.report["api_version"], API_VERSION)
        self.assertEqual(self.report["model"]["model_id"], "flow/0000/000")
        np.testing.assert_array_equal(self.arrays["node_index"], np.arange(45_669))
        self.assertEqual(self.arrays["node_type"].shape, (45_669,))
        self.assertEqual(self.arrays["input_uv"].shape, (721, 2))
        for name, record in self.report["stimuli"].items():
            with self.subTest(stimulus=name):
                self.assertEqual(record["flyvis_input_shape"], [1, FRAME_COUNT, 1, 721])
                activity = self.arrays[f"{name}_activity"]
                self.assertEqual(activity.shape, (FRAME_COUNT, 45_669))
                self.assertEqual(activity.dtype, np.float32)
                self.assertTrue(np.isfinite(activity).all())
        self.assertEqual(
            self.report["raw_data"]["sha256"],
            hashlib.sha256((self.output / "responses.npz").read_bytes()).hexdigest(),
        )

    def test_controlled_stimuli_produce_distinct_responses(self) -> None:
        """Matching initial disks give matching first steps and diverge with motion."""
        for first, second in combinations(self.report["stimuli"], 2):
            with self.subTest(first=first, second=second):
                np.testing.assert_array_equal(
                    self.arrays[f"{first}_luminance"][0], self.arrays[f"{second}_luminance"][0]
                )
                np.testing.assert_array_equal(
                    self.arrays[f"{first}_activity"][0], self.arrays[f"{second}_activity"][0]
                )
                self.assertGreater(self.report["pairwise_activity_rmse"][f"{first}_vs_{second}"], 1e-4)
        self.assertGreater(
            np.count_nonzero(self.arrays["looming_luminance"][-1] < 0.5),
            np.count_nonzero(self.arrays["looming_luminance"][0] < 0.5),
        )

    def test_exact_cpu_replay_from_gray_state(self) -> None:
        """Independent initialization reproduces the full moving response."""
        model = FlyvisInference(self.data)
        activity = model.predict(self.arrays["moving_luminance"], dt_s=DT_S)
        np.testing.assert_array_equal(activity, self.arrays["moving_activity"])
        # Reusing the buffer after a different sequence must not retain its state.
        model.predict(self.arrays["looming_luminance"], dt_s=DT_S)
        replay = model.predict(self.arrays["moving_luminance"], dt_s=DT_S)
        np.testing.assert_array_equal(replay, activity)

    def test_rejects_unverified_weights_archive(self) -> None:
        """Reject a mismatched archive before trying to initialize the model."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ARCHIVE).write_bytes(b"invalid archive")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                FlyvisInference(root)
