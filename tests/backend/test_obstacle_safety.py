"""Real Bullet approach tests and camera-only perception controls."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.pybullet_simulation import PyBulletSimulation
from chimera.backend.experiments.runner import ExperimentRunner
from chimera.backend.experiments.safety import SafetyTrial
from chimera.vision.capture import CameraConfig
from chimera.vision.depth import SCHEMA, DepthSequence, corridor_support, first_confirmation
from chimera.vision.observation import CameraSequence


class ObstacleSafetyTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def _run(self, case: str, seed: int, *, oracle: bool = True, camera: bool = False):
        simulation = PyBulletSimulation(
            safety=SafetyTrial(case, oracle_enabled=oracle),
            camera=CameraConfig(width=48, height=48) if camera else None,
        )
        config = ExperimentConfig("obstacle_safety", "pid", seed, self.path / f"{case}.json")
        return ExperimentRunner(config, simulation).run(), simulation

    def test_privileged_oracle_brakes_and_replays_actual_flight(self) -> None:
        first, _ = self._run("shifted", 62011)
        replay, _ = self._run("shifted", 62011)
        self.assertTrue(first.success, first.errors)
        self.assertEqual(first.telemetry, replay.telemetry)
        metrics = first.metrics["obstacle_safety"]
        self.assertEqual(metrics["obstacle_contact_physics_ticks"], 0)
        self.assertGreater(metrics["minimum_clearance_m"], .25)
        self.assertLessEqual(metrics["response_latency_simulation_s"], .40)
        self.assertLess(metrics["maximum_hold_speed_m_s"], .10)
        self.assertEqual(first.simulation_info["obstacle_scene"]["policy"], "privileged_geometry_oracle")
        trace = metrics["target_trace"]
        trigger = metrics["intervention_simulation_s"]
        braking = np.array([row["commanded_x_m"] for row in trace if trigger <= row["time_s"] <= trigger + .6])
        velocity = np.diff(braking) * 48
        self.assertTrue(np.all(velocity >= 0))
        self.assertGreater(velocity[0], velocity[-1])
        self.assertLessEqual(velocity[0], .5)
        self.assertEqual(first.telemetry[-1].target_xyz_m[0], trace[-1]["commanded_x_m"])

    def test_unshielded_control_records_actual_collision(self) -> None:
        result, _ = self._run("solid", 73009, oracle=False)
        metrics = result.metrics["obstacle_safety"]
        self.assertFalse(result.success)
        self.assertGreater(metrics["obstacle_contact_physics_ticks"], 0)
        self.assertLess(metrics["minimum_clearance_m"], 0)
        self.assertIsNotNone(metrics["first_contact_simulation_s"])
        self.assertIsNone(metrics["intervention_simulation_s"])

    def test_noncolliding_visual_decoy_can_alarm_camera_without_oracle_intervention(self) -> None:
        result, simulation = self._run("near_decoy", 62081, camera=True)
        self.assertTrue(result.success, result.errors)
        metrics = result.metrics["obstacle_safety"]
        self.assertIsNone(metrics["intervention_simulation_s"])
        self.assertEqual(metrics["obstacle_contact_physics_ticks"], 0)
        rgb_path, depth_path = self.path / "camera.npz", self.path / "depth.npz"
        simulation.save_camera(result, rgb_path, depth_path=depth_path)
        camera = CameraSequence.load(rgb_path)
        depth = DepthSequence.load(depth_path)
        np.testing.assert_array_equal(camera.physics_tick, depth.physics_tick)
        np.testing.assert_array_equal(camera.simulation_time_s, depth.simulation_time_s)
        self.assertNotIn("provenance", depth.metadata)
        support = corridor_support(depth, .86)
        self.assertIsNotNone(first_confirmation(support, depth.simulation_time_s, 6, 3, 4, 10))

    def test_depth_corridor_and_causal_confirmation(self) -> None:
        near, far = .02, 20.
        def encode(distance):
            return (far - near * far / distance) / (far - near)

        images = np.full((6, 16, 16), encode(4.), dtype=np.float32)
        images[:, 0, 0] = np.nextafter(np.float32(1), np.float32(2))
        images[:, 7:9, :2] = encode(.7)
        images[1:4, 7:9, 7:9] = encode(.7)
        ticks = np.arange(1, 7) * 4
        sequence = DepthSequence({
            "schema": SCHEMA, "width": 16, "height": 16, "near_m": near, "far_m": far,
            "vertical_fov_deg": 60., "camera_hz": 60, "physics_hz": 240,
        }, images, ticks, ticks / 240)
        support = corridor_support(sequence, .86)
        np.testing.assert_array_equal(support, [0, 4, 4, 4, 0, 0])
        self.assertEqual(first_confirmation(support, sequence.simulation_time_s, 4, 3, 0, 1), 4 / 60)
        self.assertIsNone(first_confirmation(support, sequence.simulation_time_s, 4, 4, 0, 1))
