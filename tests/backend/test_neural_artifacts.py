"""Exercise the portable observation contract in the physics environment."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from chimera.backend.experiments.artifacts import attach_neural_observation, load_neural_observation
from chimera.neural.observation import SCHEMA, NeuralObservation
from chimera.vision.observation import FLYVIS_CONVERSION, SCHEMA as CAMERA_SCHEMA


class NeuralArtifactTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.report_path = root / "flight" / "report.json"
        self.report_path.parent.mkdir()
        self.artifact = root / "observations" / "activity.npz"
        self.report = {
            "experiment_id": "test-flight",
            "config": {
                "scenario_name": "hover_test", "controller_name": "pid", "random_seed": 42,
                "physics_hz": 240, "control_hz": 48,
            },
            "telemetry": [{"time_s": 0.0}, {"time_s": 12 / 240}],
        }
        self.report_path.write_text(json.dumps(self.report), encoding="utf-8")
        # Small arrays exercise the serialization contract. Real model responses
        # are exercised in the separate Flyvis integration suite.
        self.observation = NeuralObservation(
            metadata={
                "schema": SCHEMA,
                "inference_api": "1.0",
                "camera_schema": CAMERA_SCHEMA,
                "camera_archive_sha256": "a" * 64,
                "camera": {
                    "schema": CAMERA_SCHEMA, "physics_hz": 240, "camera_hz": 60,
                    "provenance": {
                        "source": "cf2x_body_camera", "experiment_id": "test-flight",
                        "scenario": "hover_test", "controller": "pid", "seed": 42, "control_hz": 48,
                    },
                },
                "frame_count": 3,
                "dt_s": 1 / 60,
                "image_conversion": FLYVIS_CONVERSION,
                "model": {"node_count": 2, "archive_sha256": "b" * 64, "checkpoint_sha256": "c" * 64},
            },
            physics_tick=np.array([4, 8, 12]),
            simulation_time_s=np.array([4, 8, 12]) / 240,
            luminance=np.full((3, 721), 0.5, dtype=np.float32),
            input_uv=np.zeros((721, 2), dtype=int),
            activity=np.zeros((3, 2), dtype=np.float32),
            node_index=np.arange(2),
            node_type=np.array(["R1", "R2"]),
        )

    def test_relative_link_round_trip_preserves_report(self) -> None:
        self.observation.save(self.artifact, overwrite=False)
        attach_neural_observation(self.report_path, self.artifact)
        result = load_neural_observation(self.report_path)
        self.assertEqual(result.metadata, self.observation.metadata)
        np.testing.assert_array_equal(result.physics_tick, self.observation.physics_tick)
        np.testing.assert_array_equal(result.activity, self.observation.activity)
        report = json.loads(self.report_path.read_text())
        link = report.pop("artifacts")["neural_observation"]
        self.assertEqual(link["path"], "../observations/activity.npz")
        self.assertEqual(link["schema"], SCHEMA)
        self.assertEqual(report, self.report)

        with self.assertRaises(FileExistsError):
            self.observation.save(self.artifact, overwrite=False)
        with self.artifact.open("ab") as output:
            output.write(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            load_neural_observation(self.report_path)

    def test_rejects_mismatched_or_incomplete_recording(self) -> None:
        self.observation.save(self.artifact)
        for key, value, message in (
            ("experiment_id", "other-flight", "provenance"),
            ("telemetry", [{"time_s": 20 / 240}], "incomplete"),
        ):
            with self.subTest(key=key):
                original = json.dumps({**self.report, key: value})
                self.report_path.write_text(original, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    attach_neural_observation(self.report_path, self.artifact)
                self.assertEqual(self.report_path.read_text(), original)

    def test_rejects_invalid_arrays_and_clock(self) -> None:
        cases = (
            ({"physics_tick": np.array([4, 12, 16])}, "consecutive"),
            ({"physics_tick": np.array([4, 4, 8])}, "consecutive"),
            ({"simulation_time_s": np.arange(1, 4) / 48}, "timestamps"),
            ({"metadata": {**self.observation.metadata, "dt_s": 1 / 48}}, "interval"),
            ({"luminance": np.zeros((3, 720), dtype=np.float32)}, "luminance"),
            ({"luminance": np.full((3, 721), 1.01, dtype=np.float32)}, "luminance"),
            ({"activity": np.full((3, 2), np.nan, dtype=np.float32)}, "activity"),
            ({"metadata": {**self.observation.metadata, "schema": "unknown"}}, "schema"),
        )
        for overrides, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    replace(self.observation, **overrides)

    def test_corrupt_camera_cli_fails_before_loading_model(self) -> None:
        corrupt = self.report_path.parent / "bad.npz"
        corrupt.write_bytes(b"PK\x03\x04truncated")
        result = subprocess.run(
            [sys.executable, "-m", "chimera.neural.camera", str(corrupt),
             "--output", str(self.artifact), "--experiment", str(self.report_path)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Neural observation error:", result.stderr)
        self.assertFalse(self.artifact.exists())
        self.assertEqual(json.loads(self.report_path.read_text()), self.report)
