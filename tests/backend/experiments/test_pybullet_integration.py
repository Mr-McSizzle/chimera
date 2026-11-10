"""Acceptance tests for experiments driven by real PyBullet state."""

from __future__ import annotations

import json
import math
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.exceptions import ConfigurationError
from chimera.backend.experiments.pybullet_simulation import PyBulletSimulation
from chimera.backend.experiments.runner import ExperimentRunner
from chimera.simulation import run_mission


class PyBulletExperimentTest(unittest.TestCase):
    """Exercise real physics, scenario evaluation, and JSON persistence."""

    def setUp(self) -> None:
        """Store experiment reports in an automatically cleaned temporary directory."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / "experiment.json"

    def test_hover_report_and_replay_at_configured_rate(self) -> None:
        """A configured 60 Hz hover lands and repeats on the same runner."""
        config = ExperimentConfig("hover_test", "pid", 42, self.output, control_hz=60)
        simulation = PyBulletSimulation(config.physics_hz, config.control_hz)
        runner = ExperimentRunner(config, simulation)
        first = runner.run()
        replay = runner.run()

        self.assertTrue(first.success, first.errors)
        self.assertEqual(first.telemetry, replay.telemetry)
        self.assertEqual(first.metrics, replay.metrics)
        self.assertNotEqual(first.experiment_id, replay.experiment_id)
        self.assertEqual(len(first.telemetry), 14 * 60 + 1)
        self.assertEqual([s.time_s for s in first.telemetry], [i / 60 for i in range(14 * 60 + 1)])
        self.assertLess(first.metrics["max_hover_error_m"], 0.15)
        self.assertGreater(max(s.velocity_xyz_m_s[2] for s in first.telemetry), 0.2)
        self.assertTrue(all(s.ground_contact for s in first.telemetry[-30:]))

        saved = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(saved, replay.to_dict())
        self.assertEqual(ExperimentConfig.from_dict(saved["config"]), config)
        self.assertEqual(saved["simulation_info"]["connection_mode"], "DIRECT")
        self.assertEqual(saved["simulation_info"]["seed"], 42)
        self.assertEqual(saved["simulation_info"]["physics_hz"], 240)
        self.assertEqual(saved["simulation_info"]["control_hz"], 60)
        self.assertIn("pybullet", saved["software_versions"])
        self.assertIn("gym-pybullet-drones", saved["software_versions"])

    def test_waypoint_run_matches_milestone_001(self) -> None:
        """The experiment path preserves the legacy trajectory, attitude, and touchdown."""
        config = ExperimentConfig("milestone_001", "pid", 0, self.output)
        result = ExperimentRunner(config, PyBulletSimulation()).run()

        self.assertTrue(result.success, result.errors)
        self.assertEqual([s.to_dict() for s in result.telemetry], [asdict(s) for s in run_mission()])
        self.assertEqual(result.metrics["settled_phases"], [
            "takeoff", "hover", "waypoint_1", "waypoint_2", "waypoint_3", "waypoint_4", "land"
        ])
        self.assertGreater(max(abs(s.attitude_rpy_rad[0]) for s in result.telemetry), 0.01)
        self.assertLess(math.hypot(*result.telemetry[-1].position_xyz_m[:2]), 0.10)

    def test_inadequate_controller_records_failed_physics_run(self) -> None:
        """Fixed low RPM on the real backend fails the hover criteria and saves a report."""
        config = ExperimentConfig("hover_test", "mock", 42, self.output)
        result = ExperimentRunner(config, PyBulletSimulation()).run()

        self.assertFalse(result.success)
        self.assertTrue(any("hover" in error for error in result.errors))
        self.assertLess(max(s.position_xyz_m[2] for s in result.telemetry), 0.05)
        self.assertTrue(result.telemetry[-1].ground_contact)
        saved = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertFalse(saved["success"])
        self.assertEqual(saved["simulation_info"]["physics"], "pyb")
        self.assertEqual(len(saved["telemetry"]), 14 * 48 + 1)

    def test_rejects_mismatched_timing(self) -> None:
        """Prevent a report from assigning inaccurate timestamps to physics samples."""
        config = ExperimentConfig("hover_test", "pid", 42, self.output)
        with self.assertRaisesRegex(ConfigurationError, "disagree on control_hz"):
            ExperimentRunner(config, PyBulletSimulation(control_hz=60))
        self.assertFalse(self.output.exists())
