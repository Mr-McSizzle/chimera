"""Integration tests for complete experiment execution."""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.runner import ExperimentRunner
from chimera.backend.experiments.simulation_interface import MockSimulation


class MockExperimentIntegrationTest(unittest.TestCase):
    """Integration tests using mock simulation."""
    
    def setUp(self) -> None:
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.output_path = Path(self.temp_dir) / "test_output.json"
    
    def tearDown(self) -> None:
        """Clean up test resources."""
        if Path(self.temp_dir).exists():
            shutil.rmtree(self.temp_dir)
    
    def test_hover_test_experiment_completes(self) -> None:
        """Hover test experiment runs to completion with mock simulation."""
        config = ExperimentConfig(
            scenario_name="hover_test",
            controller_name="mock",
            random_seed=42,
            output_path=self.output_path,
            metadata={"test": "hover_integration"}
        )
        sim = MockSimulation()
        runner = ExperimentRunner(config, sim)
        
        result = runner.run()
        
        # Verify result structure
        self.assertIsNotNone(result.experiment_id)
        self.assertIsNotNone(result.timestamp)
        self.assertGreater(len(result.telemetry), 0)
        
        # Verify file was created
        self.assertTrue(self.output_path.exists())
        
        # Verify JSON format
        with open(self.output_path) as f:
            data = json.load(f)
        self.assertIn("experiment_id", data)
        self.assertIn("timestamp", data)
        self.assertIn("telemetry", data)
        self.assertIn("success", data)
        self.assertIn("config", data)
    
    def test_telemetry_format_matches_existing(self) -> None:
        """Telemetry format is compatible with existing structure."""
        config = ExperimentConfig(
            scenario_name="hover_test",
            controller_name="mock",
            random_seed=123,
            output_path=self.output_path,
            metadata={}
        )
        sim = MockSimulation()
        runner = ExperimentRunner(config, sim)
        
        result = runner.run()
        
        # Check first sample has expected fields
        sample = result.telemetry[0].to_dict()
        self.assertIn("time_s", sample)
        self.assertIn("phase", sample)
        self.assertIn("target_xyz_m", sample)
        self.assertIn("position_xyz_m", sample)
        self.assertIn("attitude_rpy_rad", sample)
        self.assertIn("velocity_xyz_m_s", sample)
        self.assertIn("ground_contact", sample)
        
        # Check list lengths
        self.assertEqual(len(sample["target_xyz_m"]), 3)
        self.assertEqual(len(sample["position_xyz_m"]), 3)
        self.assertEqual(len(sample["attitude_rpy_rad"]), 3)
        self.assertEqual(len(sample["velocity_xyz_m_s"]), 3)
    
    def test_milestone_001_scenario_with_mock(self) -> None:
        """Milestone 001 scenario runs with mock simulation."""
        config = ExperimentConfig(
            scenario_name="milestone_001",
            controller_name="mock",
            random_seed=0,
            output_path=self.output_path,
            metadata={}
        )
        sim = MockSimulation()
        runner = ExperimentRunner(config, sim)
        
        result = runner.run()
        
        # Should complete all phases
        self.assertGreater(len(result.telemetry), 100)
        
        # Check phases are recorded
        phases_seen = set(s.phase for s in result.telemetry)
        self.assertIn("takeoff", phases_seen)
        self.assertIn("hover", phases_seen)
        self.assertIn("waypoint_1", phases_seen)
        self.assertIn("land", phases_seen)
    
    def test_experiment_metadata_included(self) -> None:
        """Experiment result includes software and hardware metadata."""
        config = ExperimentConfig(
            scenario_name="hover_test",
            controller_name="mock",
            random_seed=99,
            output_path=self.output_path,
            metadata={"custom_field": "test_value"}
        )
        sim = MockSimulation()
        runner = ExperimentRunner(config, sim)
        
        result = runner.run()
        
        # Check software versions
        self.assertIn("python", result.software_versions)
        self.assertIn("numpy", result.software_versions)
        
        # Check hardware info
        self.assertIn("platform", result.hardware_info)
        self.assertIn("architecture", result.hardware_info)
        
        # Check custom metadata persisted
        self.assertEqual(result.config.metadata["custom_field"], "test_value")
    
    def test_reproducibility_with_same_seed(self) -> None:
        """Two runs with same seed produce identical telemetry (mock sim)."""
        config = ExperimentConfig(
            scenario_name="hover_test",
            controller_name="mock",
            random_seed=42,
            output_path=self.output_path,
            metadata={}
        )
        
        # Run 1
        sim1 = MockSimulation()
        runner1 = ExperimentRunner(config, sim1)
        result1 = runner1.run()
        
        # Run 2
        sim2 = MockSimulation()
        output_path2 = Path(self.temp_dir) / "test_output2.json"
        config2 = ExperimentConfig(
            scenario_name="hover_test",
            controller_name="mock",
            random_seed=42,
            output_path=output_path2,
            metadata={}
        )
        runner2 = ExperimentRunner(config2, sim2)
        result2 = runner2.run()
        
        # Compare telemetry
        self.assertEqual(len(result1.telemetry), len(result2.telemetry))
        for s1, s2 in zip(result1.telemetry, result2.telemetry):
            self.assertAlmostEqual(s1.time_s, s2.time_s, places=6)
            self.assertEqual(s1.phase, s2.phase)
            self.assertEqual(s1.position_xyz_m, s2.position_xyz_m)


if __name__ == "__main__":
    unittest.main()
