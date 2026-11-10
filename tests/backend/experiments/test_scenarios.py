"""Unit tests for experiment scenarios."""

from __future__ import annotations

import math
import unittest

from chimera.backend.experiments.scenarios import (
    Waypoint,
    Phase,
    Milestone001Scenario,
    HoverTestScenario,
    SquarePatternScenario,
    create_scenario,
    list_scenarios,
)
from chimera.backend.experiments.exceptions import ConfigurationError


class WaypointTest(unittest.TestCase):
    """Test Waypoint dataclass."""
    
    def test_waypoint_creation(self) -> None:
        """Waypoint can be created with valid coordinates."""
        wp = Waypoint(1.0, 2.0, 3.0)
        self.assertEqual(wp.x, 1.0)
        self.assertEqual(wp.y, 2.0)
        self.assertEqual(wp.z, 3.0)
    
    def test_waypoint_is_frozen(self) -> None:
        """Waypoint is immutable."""
        wp = Waypoint(1.0, 2.0, 3.0)
        with self.assertRaises(Exception):  # FrozenInstanceError or AttributeError
            wp.x = 5.0  # type: ignore
    
    def test_waypoint_to_array(self) -> None:
        """Waypoint converts to numpy array correctly."""
        wp = Waypoint(1.0, 2.0, 3.0)
        arr = wp.to_array()
        self.assertEqual(arr.shape, (3,))
        self.assertAlmostEqual(arr[0], 1.0)
        self.assertAlmostEqual(arr[1], 2.0)
        self.assertAlmostEqual(arr[2], 3.0)
    
    def test_waypoint_to_list(self) -> None:
        """Waypoint converts to list correctly."""
        wp = Waypoint(1.0, 2.0, 3.0)
        lst = wp.to_list()
        self.assertEqual(lst, [1.0, 2.0, 3.0])
    
    def test_waypoint_rejects_infinity(self) -> None:
        """Waypoint raises error for infinite coordinates."""
        with self.assertRaises(ValueError):
            Waypoint(math.inf, 0.0, 0.0)
    
    def test_waypoint_rejects_nan(self) -> None:
        """Waypoint raises error for NaN coordinates."""
        with self.assertRaises(ValueError):
            Waypoint(0.0, math.nan, 0.0)


class PhaseTest(unittest.TestCase):
    """Test Phase dataclass."""
    
    def test_phase_creation(self) -> None:
        """Phase can be created with valid parameters."""
        wp = Waypoint(0.0, 0.0, 1.0)
        phase = Phase("test", wp, 2.0, 4.0)
        self.assertEqual(phase.name, "test")
        self.assertEqual(phase.target, wp)
        self.assertEqual(phase.transition_time_s, 2.0)
        self.assertEqual(phase.total_duration_s, 4.0)
    
    def test_phase_rejects_negative_transition_time(self) -> None:
        """Phase raises error for negative transition time."""
        wp = Waypoint(0.0, 0.0, 1.0)
        with self.assertRaises(ValueError):
            Phase("test", wp, -1.0, 4.0)
    
    def test_phase_rejects_negative_duration(self) -> None:
        """Phase raises error for negative total duration."""
        wp = Waypoint(0.0, 0.0, 1.0)
        with self.assertRaises(ValueError):
            Phase("test", wp, 2.0, -1.0)
    
    def test_phase_rejects_transition_exceeding_duration(self) -> None:
        """Phase raises error when transition time exceeds total duration."""
        wp = Waypoint(0.0, 0.0, 1.0)
        with self.assertRaises(ValueError):
            Phase("test", wp, 5.0, 4.0)


class Milestone001ScenarioTest(unittest.TestCase):
    """Test Milestone001Scenario."""
    
    def setUp(self) -> None:
        """Set up test fixtures."""
        self.scenario = Milestone001Scenario()
    
    def test_scenario_name(self) -> None:
        """Scenario has correct name."""
        self.assertEqual(self.scenario.name, "milestone_001")
    
    def test_start_position(self) -> None:
        """Start position matches existing milestone."""
        start = self.scenario.start_position
        self.assertEqual(start.x, 0.0)
        self.assertEqual(start.y, 0.0)
        self.assertAlmostEqual(start.z, 0.0125, places=4)
    
    def test_phase_count(self) -> None:
        """Scenario has 7 phases (takeoff, hover, 4 waypoints, landing)."""
        self.assertEqual(len(self.scenario.phases), 7)
    
    def test_phase_names(self) -> None:
        """Phase names follow expected pattern."""
        expected_names = [
            "takeoff", "hover",
            "waypoint_1", "waypoint_2", "waypoint_3", "waypoint_4",
            "land"
        ]
        actual_names = [p.name for p in self.scenario.phases]
        self.assertEqual(actual_names, expected_names)
    
    def test_first_waypoint_coordinates(self) -> None:
        """First waypoint is at (0.75, 0, 1)."""
        waypoint_phase = self.scenario.phases[2]  # After takeoff and hover
        self.assertEqual(waypoint_phase.name, "waypoint_1")
        target = waypoint_phase.target
        self.assertAlmostEqual(target.x, 0.75, places=4)
        self.assertAlmostEqual(target.y, 0.0, places=4)
        self.assertAlmostEqual(target.z, 1.0, places=4)
    
    def test_all_waypoint_coordinates(self) -> None:
        """All waypoints match expected pattern."""
        expected = [(0.75, 0.0, 1.0), (0.75, 0.75, 1.0), (0.0, 0.75, 1.0), (0.0, 0.0, 1.0)]
        waypoint_phases = self.scenario.phases[2:6]
        for phase, (x, y, z) in zip(waypoint_phases, expected):
            self.assertAlmostEqual(phase.target.x, x, places=4)
            self.assertAlmostEqual(phase.target.y, y, places=4)
            self.assertAlmostEqual(phase.target.z, z, places=4)
    
    def test_landing_target_below_ground(self) -> None:
        """Landing phase targets below ground to ensure contact."""
        landing_phase = self.scenario.phases[-1]
        self.assertEqual(landing_phase.name, "land")
        self.assertLess(landing_phase.target.z, 0.0)


class HoverTestScenarioTest(unittest.TestCase):
    """Test HoverTestScenario."""
    
    def setUp(self) -> None:
        """Set up test fixtures."""
        self.scenario = HoverTestScenario()
    
    def test_scenario_name(self) -> None:
        """Scenario has correct name."""
        self.assertEqual(self.scenario.name, "hover_test")
    
    def test_phase_count(self) -> None:
        """Scenario has 3 phases (takeoff, hover, land)."""
        self.assertEqual(len(self.scenario.phases), 3)
    
    def test_hover_duration(self) -> None:
        """Hover phase lasts 5 seconds."""
        hover_phase = self.scenario.phases[1]
        self.assertEqual(hover_phase.name, "hover")
        self.assertEqual(hover_phase.total_duration_s, 5)


class SquarePatternScenarioTest(unittest.TestCase):
    """Test SquarePatternScenario."""
    
    def setUp(self) -> None:
        """Set up test fixtures."""
        self.scenario = SquarePatternScenario()
    
    def test_scenario_name(self) -> None:
        """Scenario has correct name."""
        self.assertEqual(self.scenario.name, "square_pattern")
    
    def test_phase_count(self) -> None:
        """Scenario has 6 phases (takeoff, 4 corners, land)."""
        self.assertEqual(len(self.scenario.phases), 6)
    
    def test_corner_phases(self) -> None:
        """Corner phases are named sequentially."""
        corner_phases = [p for p in self.scenario.phases if "corner" in p.name]
        self.assertEqual(len(corner_phases), 4)
        for i, phase in enumerate(corner_phases, 1):
            self.assertEqual(phase.name, f"corner_{i}")


class ScenarioFactoryTest(unittest.TestCase):
    """Test scenario factory functions."""
    
    def test_create_scenario_milestone_001(self) -> None:
        """Can create milestone_001 scenario by name."""
        scenario = create_scenario("milestone_001")
        self.assertIsInstance(scenario, Milestone001Scenario)
    
    def test_create_scenario_hover_test(self) -> None:
        """Can create hover_test scenario by name."""
        scenario = create_scenario("hover_test")
        self.assertIsInstance(scenario, HoverTestScenario)
    
    def test_create_scenario_square_pattern(self) -> None:
        """Can create square_pattern scenario by name."""
        scenario = create_scenario("square_pattern")
        self.assertIsInstance(scenario, SquarePatternScenario)
    
    def test_create_scenario_unknown_raises_error(self) -> None:
        """Creating unknown scenario raises ConfigurationError."""
        with self.assertRaises(ConfigurationError) as cm:
            create_scenario("nonexistent_scenario")
        self.assertIn("Unknown scenario", str(cm.exception))
        self.assertIn("nonexistent_scenario", str(cm.exception))
    
    def test_list_scenarios_returns_all(self) -> None:
        """List scenarios returns all registered scenarios."""
        scenarios = list_scenarios()
        self.assertIn("milestone_001", scenarios)
        self.assertIn("hover_test", scenarios)
        self.assertIn("square_pattern", scenarios)
        self.assertGreaterEqual(len(scenarios), 3)


if __name__ == "__main__":
    unittest.main()
