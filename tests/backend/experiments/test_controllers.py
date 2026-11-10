"""Unit tests for controllers."""

from __future__ import annotations

import unittest

import numpy as np

from chimera.backend.experiments.controllers import (
    MockController,
    ControllerFactory,
)
from chimera.backend.experiments.exceptions import ControllerError


class MockControllerTest(unittest.TestCase):
    """Test MockController."""
    
    def test_returns_constant_rpm(self) -> None:
        """Mock controller returns constant RPM values."""
        controller = MockController(base_rpm=5000.0)
        state = np.zeros(20)
        target = np.array([0.0, 0.0, 1.0])
        
        rpm = controller.compute_control(state, target, 1/48)
        
        self.assertEqual(rpm.shape, (4,))
        self.assertTrue(np.all(rpm == 5000.0))
    
    def test_ignores_inputs(self) -> None:
        """Mock controller output doesn't depend on inputs."""
        controller = MockController(base_rpm=1000.0)
        
        rpm1 = controller.compute_control(np.zeros(20), np.array([0, 0, 1]), 0.02)
        rpm2 = controller.compute_control(np.ones(20), np.array([1, 1, 2]), 0.05)
        
        np.testing.assert_array_equal(rpm1, rpm2)


class ControllerFactoryTest(unittest.TestCase):
    """Test ControllerFactory."""
    
    def test_create_mock_controller(self) -> None:
        """Factory can create mock controller."""
        controller = ControllerFactory.create("mock")
        self.assertIsInstance(controller, MockController)
    
    def test_create_mock_with_params(self) -> None:
        """Factory passes parameters to mock controller."""
        controller = ControllerFactory.create("mock", base_rpm=3000.0)
        rpm = controller.compute_control(np.zeros(20), np.zeros(3), 0.02)
        self.assertTrue(np.all(rpm == 3000.0))
    
    def test_create_unknown_controller_raises_error(self) -> None:
        """Factory raises error for unknown controller."""
        with self.assertRaises(ControllerError) as cm:
            ControllerFactory.create("nonexistent_controller")
        self.assertIn("Unknown controller", str(cm.exception))
        self.assertIn("nonexistent_controller", str(cm.exception))
    
    def test_list_available_includes_mock(self) -> None:
        """List available controllers includes mock."""
        controllers = ControllerFactory.list_available()
        self.assertIn("mock", controllers)
        self.assertIn("pid", controllers)


if __name__ == "__main__":
    unittest.main()
