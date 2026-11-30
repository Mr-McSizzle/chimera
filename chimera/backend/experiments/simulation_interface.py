"""Abstract simulation interface and mock implementation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

import numpy as np


class SimulationInterface(ABC):
    """Abstract interface to simulation backend.
    
    This interface decouples the experiment runner from the specific
    simulation implementation, enabling testing with mocks and supporting
    future alternative physics engines.
    """
    
    def get_metadata(self) -> dict[str, Any]:
        """Identify the selected backend explicitly in saved experiment results."""
        return {"backend": f"{type(self).__module__}.{type(self).__name__}"}

    @abstractmethod
    def reset(self, start_pos: np.ndarray, seed: int) -> np.ndarray:
        """Reset simulation to initial state.
        
        Args:
            start_pos: Initial position [x, y, z] in meters.
            seed: Random seed for deterministic execution.
            
        Returns:
            Initial observation array.
        """
        pass
    
    @abstractmethod
    def step(self, action: np.ndarray) -> tuple[np.ndarray, bool, bool]:
        """Execute one control step.
        
        Args:
            action: Motor RPM commands (4,).
            
        Returns:
            Tuple of (observation, terminated, truncated).
        """
        pass
    
    @abstractmethod
    def get_contact_state(self) -> bool:
        """Check if drone is in contact with ground.
        
        Returns:
            True if ground contact detected.
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """Clean up simulation resources."""
        pass


class MockSimulation(SimulationInterface):
    """Deterministic mock simulation for testing.
    
    This mock returns predictable, physically unrealistic trajectories
    for fast unit testing without requiring PyBullet.
    """
    
    def __init__(self, control_hz: int = 48) -> None:
        """Initialize mock simulation.
        
        Args:
            control_hz: Control frequency in Hz.
        """
        self.control_hz = control_hz
        self.step_count = 0
        self.start_position = np.array([0.0, 0.0, 0.0125])
        self.current_position = self.start_position.copy()
        self.closed = False
        self._seed = 0
    
    def reset(self, start_pos: np.ndarray, seed: int) -> np.ndarray:
        """Reset to initial state.
        
        Args:
            start_pos: Initial position [x, y, z].
            seed: Random seed (stored but not used in deterministic mock).
            
        Returns:
            Initial observation.
        """
        self.step_count = 0
        self.start_position = start_pos.copy()
        self.current_position = start_pos.copy()
        self._seed = seed
        return self._create_observation()
    
    def step(self, action: np.ndarray) -> tuple[np.ndarray, bool, bool]:
        """Execute one step with simple upward motion.
        
        Args:
            action: Motor commands (ignored in mock).
            
        Returns:
            (observation, terminated, truncated).
        """
        self.step_count += 1
        
        # Simple upward motion for first 100 steps, then hold
        if self.step_count <= 100:
            self.current_position[2] += 0.01  # Rise at 0.01m per step
        
        return self._create_observation(), False, False
    
    def get_contact_state(self) -> bool:
        """Check ground contact.
        
        Returns:
            True only at initial reset.
        """
        return self.step_count == 0 and self.current_position[2] < 0.02
    
    def close(self) -> None:
        """Mark as closed."""
        self.closed = True
    
    def _create_observation(self) -> np.ndarray:
        """Create observation array matching CtrlAviary format.
        
        Returns:
            Observation array with position, quaternion, RPY, velocity, etc.
        """
        # CtrlAviary observation: XYZ, quaternion, RPY, velocity, angular vel, RPM
        obs = np.zeros(20)
        obs[0:3] = self.current_position  # Position XYZ
        obs[3:7] = [0.0, 0.0, 0.0, 1.0]  # Quaternion (identity)
        obs[7:10] = [0.0, 0.0, 0.0]  # RPY (level)
        obs[10:13] = [0.0, 0.0, 0.0]  # Velocity (stationary in mock)
        obs[13:16] = [0.0, 0.0, 0.0]  # Angular velocity
        obs[16:20] = [0.0, 0.0, 0.0, 0.0]  # Motor RPMs
        return obs
