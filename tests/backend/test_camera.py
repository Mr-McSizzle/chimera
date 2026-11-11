"""Exercise versioned camera data from real headless PyBullet rendering."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.pybullet_simulation import PyBulletSimulation
from chimera.backend.experiments.runner import ExperimentRunner
from chimera.vision.capture import CameraConfig
from chimera.vision.fixtures import render_fixture
from chimera.vision.observation import SCHEMA, CameraSequence


class FixtureCameraTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixtures = {name: render_fixture(name)[0] for name in ("stationary", "moving", "looming")}

    def test_archive_round_trip_and_repeatability(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "camera.npz"
            for name, first in self.fixtures.items():
                with self.subTest(fixture=name):
                    first.save(archive)
                    loaded = CameraSequence.load(archive)
                    repeat, _ = render_fixture(name)
                    self.assertEqual(loaded.metadata, repeat.metadata)
                    self.assertEqual(loaded.metadata["schema"], SCHEMA)
                    self.assertEqual(loaded.metadata["pixel_format"], "RGB8")
                    self.assertEqual(loaded.metadata["renderer"], "ER_TINY_RENDERER")
                    self.assertEqual(loaded.rgb.shape, (40, 96, 96, 3))
                    self.assertEqual(loaded.rgb.dtype, np.uint8)
                    np.testing.assert_array_equal(loaded.rgb, repeat.rgb)
                    np.testing.assert_array_equal(loaded.physics_tick, np.arange(4, 161, 4))
                    np.testing.assert_array_equal(loaded.simulation_time_s, repeat.simulation_time_s)
                    np.testing.assert_array_equal(loaded.camera_world_xyz_m, repeat.camera_world_xyz_m)
                    np.testing.assert_array_equal(
                        loaded.camera_world_orientation_xyzw, repeat.camera_world_orientation_xyzw
                    )

    def test_renderer_resolves_translation_and_expansion(self) -> None:
        still, moving, looming = (self.fixtures[name].rgb for name in ("stationary", "moving", "looming"))
        np.testing.assert_array_equal(still, np.broadcast_to(still[0], still.shape))
        np.testing.assert_array_equal(moving[0], still[0])
        np.testing.assert_array_equal(looming[0], still[0])
        moving_mask = moving[..., 0] < 80
        self.assertGreater(np.where(moving_mask[-1])[1].mean(), np.where(moving_mask[0])[1].mean() + 10)
        looming_mask = looming[..., 0] < 80
        self.assertGreater(looming_mask[-1].sum(), 4 * looming_mask[0].sum())

    def test_native_interval_and_flyvis_layout(self) -> None:
        camera = self.fixtures["moving"]
        uv = np.array([
            (u, v) for u in range(-15, 16) for v in range(-15, 16) if abs(u + v) <= 15
        ])
        luminance = camera.to_flyvis_luminance(uv)
        self.assertEqual(luminance.shape, (40, 721))
        self.assertEqual(luminance.dtype, np.float32)
        self.assertTrue(np.isfinite(luminance).all())
        self.assertGreaterEqual(luminance.min(), 0)
        self.assertLessEqual(luminance.max(), 1)
        self.assertFalse(np.array_equal(luminance[0], luminance[-1]))
        self.assertEqual(camera.dt_s, 1 / 60)
        self.assertLessEqual(camera.dt_s, 0.02)
        with self.assertRaisesRegex(ValueError, "timestamps"):
            replace(camera, simulation_time_s=camera.simulation_time_s + 1 / 48)
        with self.assertRaisesRegex(ValueError, "at least 50"):
            CameraConfig(camera_hz=48)
        with self.assertRaisesRegex(ValueError, "divide"):
            PyBulletSimulation(camera=CameraConfig(camera_hz=50))


class FlightCameraTest(unittest.TestCase):
    def test_capture_has_independent_ticks_and_preserves_seeded_flight(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = ExperimentConfig("hover_test", "pid", 42, Path(directory) / "hover.json")
            baseline = ExperimentRunner(config, PyBulletSimulation()).run()
            sim = PyBulletSimulation(camera=CameraConfig(width=64, height=48))
            runner = ExperimentRunner(config, sim)
            recorded = runner.run()
            self.assertTrue(baseline.success, baseline.errors)
            self.assertTrue(recorded.success, recorded.errors)
            self.assertEqual(baseline.telemetry, recorded.telemetry)
            self.assertEqual(baseline.metrics, recorded.metrics)
            camera = sim.camera_recording.sequence({"seed": config.random_seed})
            self.assertEqual(camera.rgb.shape, (840, 48, 64, 3))
            self.assertEqual(camera.simulation_time_s[-1], 14.0)
            np.testing.assert_array_equal(camera.physics_tick, np.arange(4, 3361, 4))
            self.assertNotEqual(camera.physics_tick[0] % 5, 0)  # Captured between controller ticks.
            self.assertGreater(camera.camera_world_xyz_m[:, 2].max(), 0.9)
            self.assertFalse(np.array_equal(camera.rgb[0], camera.rgb[420]))
            replay = runner.run()
            repeated_camera = sim.camera_recording.sequence({"seed": config.random_seed})
            self.assertEqual(recorded.telemetry, replay.telemetry)
            np.testing.assert_array_equal(camera.rgb, repeated_camera.rgb)
            np.testing.assert_array_equal(camera.simulation_time_s, repeated_camera.simulation_time_s)
            np.testing.assert_array_equal(camera.camera_world_xyz_m, repeated_camera.camera_world_xyz_m)
            np.testing.assert_array_equal(
                camera.camera_world_orientation_xyzw, repeated_camera.camera_world_orientation_xyzw
            )
