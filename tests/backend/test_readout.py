"""Test 004A controls, calibration, and the portable readout contract."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from chimera.neural.observation import SCHEMA, NeuralObservation
from chimera.neural.readout import (
    BASELINE_FRAMES,
    FEATURES,
    Detector,
    NeuralReadout,
    calibrate,
    extract_features,
    save_readout,
)
from chimera.vision.observation import FLYVIS_CONVERSION
from chimera.vision.readout_fixtures import CONDITIONS, GROUPS, render_trial


class ReadoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cameras = {name: render_trial(GROUPS[0], name) for name in CONDITIONS}

    def _observation(self, condition: str) -> NeuralObservation:
        camera = self.cameras[condition]
        count = len(camera.rgb)
        # These arrays exercise the portable contract. Model validation is
        # performed with the real checkpoint in the separate environment.
        return NeuralObservation(
            {
                "schema": SCHEMA,
                "camera_schema": camera.metadata["schema"],
                "inference_api": "1.0",
                "camera_archive_sha256": "a" * 64,
                "camera": camera.metadata,
                "frame_count": count,
                "dt_s": camera.dt_s,
                "image_conversion": FLYVIS_CONVERSION,
                "model": {"node_count": 2, "archive_sha256": "b" * 64, "checkpoint_sha256": "c" * 64},
            },
            camera.physics_tick, camera.simulation_time_s,
            np.full((count, 721), .5, dtype=np.float32), np.zeros((721, 2)),
            np.zeros((count, 2), dtype=np.float32), np.arange(2), np.array(["T4a", "T5a"]),
        )

    def test_matched_controls_separate_image_change_from_expansion(self) -> None:
        baseline = self.cameras["stationary"].rgb[:BASELINE_FRAMES]
        peaks = {}
        for condition, camera in self.cameras.items():
            np.testing.assert_array_equal(camera.rgb[:BASELINE_FRAMES], baseline)
            trace = extract_features(camera, self._observation(condition), "a" * 64)
            peaks[condition] = trace.max(axis=0)
        expansion = FEATURES.index("image_expansion")
        change = FEATURES.index("image_change")
        self.assertGreater(peaks["looming"][expansion], .02)
        for condition in set(CONDITIONS) - {"looming"}:
            self.assertLess(peaks[condition][expansion], .005)
        self.assertGreater(peaks["brightness"][change], 0)
        self.assertGreater(peaks["contrast"][change], 0)
        self.assertEqual(peaks["stationary"][change], 0)
        np.testing.assert_array_equal(render_trial(GROUPS[0], "looming").rgb, self.cameras["looming"].rgb)

    def test_calibration_and_causal_confirmation(self) -> None:
        traces = [np.r_[np.zeros(12), tail] for tail in (
            [0., 3., 3., 3., 0.], [0., 1., 1., 1., 0.], [5., 0., 0., 0., 0.],
        )]
        detector = calibrate("t4_change", traces, np.array([True, False, False]))
        self.assertEqual(detector, calibrate("t4_change", traces, np.array([True, False, False])))
        _, flags = detector.evaluate(traces[0])
        np.testing.assert_array_equal(np.flatnonzero(flags), [BASELINE_FRAMES + 3])
        for negative in traces[1:]:
            self.assertFalse(detector.evaluate(negative)[1].any())

    def test_artifact_round_trip_and_source_integrity(self) -> None:
        observation = self._observation("looming")
        trace = extract_features(self.cameras["looming"], observation, "a" * 64)[:, -1]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "observation.npz"
            path = Path(directory) / "readout.npz"
            observation.save(source)
            detector = Detector("image_expansion", 1, .02)
            result = save_readout(path, source, observation, detector, trace, "b" * 64)
            loaded = NeuralReadout.load(path)
            loaded.verify_source(path)
            self.assertEqual(loaded.metadata, result.metadata)
            np.testing.assert_array_equal(loaded.physics_tick, observation.physics_tick)
            np.testing.assert_array_equal(loaded.simulation_time_s, observation.simulation_time_s)
            np.testing.assert_array_equal(loaded.score, result.score)
            np.testing.assert_array_equal(loaded.detected, result.detected)
            with self.assertRaisesRegex(ValueError, "overwrite"):
                save_readout(source, source, observation, detector, trace, "b" * 64)
            with self.assertRaisesRegex(ValueError, "timestamps"):
                replace(loaded, simulation_time_s=loaded.simulation_time_s + 0.01)
            with self.assertRaisesRegex(ValueError, "decisions"):
                replace(loaded, detected=~loaded.detected)
            with source.open("ab") as stream:
                stream.write(b"tampered")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                loaded.verify_source(path)

    def test_rejects_camera_content_mismatch(self) -> None:
        observation = self._observation("stationary")
        with self.assertRaisesRegex(ValueError, "does not match"):
            extract_features(self.cameras["stationary"], observation, "b" * 64)
