"""Exercise the 004A features with genuine pretrained Flyvis responses."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

from chimera.neural.camera import process_camera
from chimera.neural.inference import DEFAULT_DATA_DIR, FlyvisInference
from chimera.neural.readout import FEATURES, extract_features
from chimera.vision.observation import CameraSequence


class ReadoutIntegrationTest(unittest.TestCase):
    def test_actual_model_features_on_matched_negative_control(self) -> None:
        script = """
import sys
from pathlib import Path
from chimera.vision.readout_fixtures import GROUPS, render_trial
for name in ('looming', 'brightness'):
    render_trial(GROUPS[0], name).save(Path(sys.argv[1]) / f'{name}.npz')
"""
        with tempfile.TemporaryDirectory() as directory:
            subprocess.run(
                [os.environ.get("CHIMERA_PHYSICS_PYTHON", ".venv/bin/python"), "-c", script, directory],
                check=True, capture_output=True, text=True,
            )
            torch.set_num_threads(1)
            torch.use_deterministic_algorithms(True)
            model = FlyvisInference(Path(os.environ.get("FLYVIS_ROOT_DIR", DEFAULT_DATA_DIR)))
            peaks = {}
            for name in ("looming", "brightness"):
                path = Path(directory) / f"{name}.npz"
                observed = process_camera(path, Path(directory) / f"{name}-activity.npz", model=model)
                self.assertEqual(observed.activity.shape, (48, 45669))
                trace = extract_features(
                    CameraSequence.load(path), observed, observed.metadata["camera_archive_sha256"],
                )
                self.assertTrue(np.isfinite(trace).all())
                self.assertGreater(trace[:, FEATURES.index("t4_change")].max(), 0)
                peaks[name] = trace[:, FEATURES.index("image_expansion")].max()
            self.assertGreater(peaks["looming"], .02)
            self.assertEqual(peaks["brightness"], 0)
