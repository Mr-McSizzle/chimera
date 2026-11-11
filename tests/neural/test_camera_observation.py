"""Validate actual pretrained responses to archived PyBullet camera fixtures."""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
import unittest
from itertools import combinations
from pathlib import Path

import numpy as np

from chimera.neural.camera import process_camera
from chimera.neural.inference import DEFAULT_DATA_DIR
from chimera.neural.observation import SCHEMA, NeuralObservation
from chimera.vision.observation import CameraSequence


class CameraFlyvisIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        cls.weights = Path(os.environ.get("FLYVIS_ROOT_DIR", DEFAULT_DATA_DIR))
        physics_python = os.environ.get("CHIMERA_PHYSICS_PYTHON", ".venv/bin/python")
        subprocess.run(
            [physics_python, "-m", "chimera.vision.fixtures", "--output-dir", str(cls.root)],
            check=True, capture_output=True, text=True,
        )

    def test_real_fixtures_have_aligned_distinct_and_repeatable_activity(self) -> None:
        observations = {}
        for name in ("stationary", "moving", "looming"):
            camera_path = self.root / f"{name}.npz"
            output = self.root / f"{name}-activity.npz"
            process_camera(camera_path, output, data_dir=self.weights)
            observed = NeuralObservation.load(output)
            camera = CameraSequence.load(camera_path)
            self.assertEqual(observed.metadata["schema"], SCHEMA)
            self.assertEqual(observed.metadata["camera_archive_sha256"],
                             hashlib.sha256(camera_path.read_bytes()).hexdigest())
            self.assertEqual(observed.metadata["dt_s"], 1 / 60)
            self.assertEqual(observed.activity.shape, (40, 45669))
            self.assertIn("T4a", observed.node_type)
            self.assertIn("T5a", observed.node_type)
            np.testing.assert_array_equal(observed.physics_tick, camera.physics_tick)
            np.testing.assert_array_equal(observed.simulation_time_s, camera.simulation_time_s)
            observations[name] = observed

        for first, second in combinations(observations.values(), 2):
            np.testing.assert_array_equal(first.activity[0], second.activity[0])
            self.assertGreater(np.sqrt(np.mean((first.activity - second.activity) ** 2)), 1e-4)
        replay = process_camera(
            self.root / "moving.npz", self.root / "moving-repeat.npz", data_dir=self.weights,
        )
        np.testing.assert_array_equal(replay.activity, observations["moving"].activity)
        np.testing.assert_array_equal(replay.luminance, observations["moving"].luminance)

    def test_missing_weights_do_not_publish_output(self) -> None:
        output = self.root / "missing-weights.npz"
        with self.assertRaisesRegex(FileNotFoundError, "official Flyvis pretrained download"):
            process_camera(self.root / "moving.npz", output, data_dir=self.root / "absent")
        self.assertFalse(output.exists())
