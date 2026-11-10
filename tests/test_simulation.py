"""Acceptance checks for the headless Milestone 001 route."""

from collections import defaultdict
import math
import unittest

from chimera.simulation import run_mission


class MissionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = run_mission()
        cls.phases = defaultdict(list)
        for sample in cls.samples:
            cls.phases[sample.phase].append(sample)

    def test_takeoff_and_hover(self):
        start = self.samples[0]
        self.assertLess(start.position_xyz_m[2], 0.02)
        takeoff_end = self.phases["takeoff"][-1]
        self.assertLess(math.dist(takeoff_end.position_xyz_m, (0, 0, 1)), 0.10)
        hover = self.phases["hover"]
        self.assertEqual(len(hover), 96)
        self.assertLess(max(math.dist(sample.position_xyz_m, (0, 0, 1)) for sample in hover), 0.10)
        self.assertLess(max(math.hypot(*sample.velocity_xyz_m_s) for sample in hover), 0.15)

    def test_four_waypoints_in_order(self):
        self.assertEqual(
            list(self.phases),
            ["start", "takeoff", "hover", "waypoint_1", "waypoint_2", "waypoint_3", "waypoint_4", "land"],
        )
        waypoints = ((0.75, 0, 1), (0.75, 0.75, 1), (0, 0.75, 1), (0, 0, 1))
        for index, goal in enumerate(waypoints, 1):
            with self.subTest(waypoint=index):
                settled = self.phases[f"waypoint_{index}"][-24:]
                self.assertEqual(len(settled), 24)
                for sample in settled:
                    self.assertLess(math.dist(sample.position_xyz_m, goal), 0.10)
                    self.assertLess(math.hypot(*sample.velocity_xyz_m_s), 0.15)

    def test_lands_and_stays_on_pad(self):
        landing = self.phases["land"]
        self.assertFalse(landing[0].ground_contact)
        for phase in ("hover", "waypoint_1", "waypoint_2", "waypoint_3", "waypoint_4"):
            with self.subTest(phase=phase):
                self.assertFalse(any(sample.ground_contact for sample in self.phases[phase]))
        for sample in landing[-24:]:
            self.assertTrue(sample.ground_contact)
            self.assertLess(math.hypot(*sample.position_xyz_m[:2]), 0.10)
            self.assertLess(abs(sample.position_xyz_m[2] - 0.0125), 0.01)
            self.assertLess(math.hypot(*sample.velocity_xyz_m_s), 0.05)

    def test_fixed_timestamps_and_bounded_finite_motion(self):
        self.assertEqual(len(self.samples), 29 * 48 + 1)
        for tick, sample in enumerate(self.samples):
            self.assertEqual(sample.time_s, tick / 48)
            values = (*sample.position_xyz_m, *sample.attitude_rpy_rad, *sample.velocity_xyz_m_s)
            self.assertTrue(all(math.isfinite(value) for value in values), f"tick {tick}")
            self.assertGreaterEqual(sample.position_xyz_m[2], 0)
            self.assertLess(sample.position_xyz_m[2], 1.25)
            self.assertLess(math.hypot(*sample.velocity_xyz_m_s), 1.5)
            self.assertLess(max(abs(angle) for angle in sample.attitude_rpy_rad), math.radians(25))

    def test_headless_repeatability(self):
        self.assertEqual(self.samples, run_mission())
