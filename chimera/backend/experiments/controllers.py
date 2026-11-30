"""Controller factory and implementations."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from chimera.backend.experiments.exceptions import ControllerError


class ControllerInterface(ABC):
    """Abstract interface for flight controllers."""

    def reset(self) -> None:
        """Clear controller history before an experiment, if the controller has state."""
    
    @abstractmethod
    def compute_control(
        self,
        state: np.ndarray,
        target: np.ndarray,
        dt: float
    ) -> np.ndarray:
        """Compute motor commands from state and target.
        
        Args:
            state: Full observation from simulation.
            target: Target XYZ position (3,).
            dt: Control timestep in seconds.
            
        Returns:
            Motor RPM commands (4,).
        """
        pass


class MockController(ControllerInterface):
    """Mock controller for testing that returns safe constants.
    
    This controller returns fixed RPM values sufficient to keep
    the mock simulation running without realistic physics.
    """
    
    def __init__(self, base_rpm: float = 10000.0) -> None:
        """Initialize mock controller.
        
        Args:
            base_rpm: Base RPM value to return.
        """
        self.base_rpm = base_rpm
    
    def compute_control(
        self,
        state: np.ndarray,
        target: np.ndarray,
        dt: float
    ) -> np.ndarray:
        """Return constant RPM values.
        
        Args:
            state: Observation (ignored).
            target: Target position (ignored).
            dt: Timestep (ignored).
            
        Returns:
            Fixed RPM array (4,).
        """
        return np.full(4, self.base_rpm)


class PIDController(ControllerInterface):
    """Wrapper for DSLPIDControl from gym-pybullet-drones.
    
    This controller integrates Codex's existing PID implementation
    without modification.
    """
    
    def __init__(self) -> None:
        """Initialize PID controller."""
        try:
            from gym_pybullet_drones.control.DSLPIDControl import DSLPIDControl
            from gym_pybullet_drones.utils.enums import DroneModel
        except ImportError as e:
            raise ControllerError(
                "Failed to import gym-pybullet-drones. "
                "Ensure it is installed."
            ) from e
        
        self._controller = DSLPIDControl(drone_model=DroneModel.CF2X)
        self._dt = 1.0 / 48.0  # Default control timestep
    
    def reset(self) -> None:
        """Clear the upstream PID integrators and control counter."""
        self._controller.reset()

    def compute_control(
        self,
        state: np.ndarray,
        target: np.ndarray,
        dt: float
    ) -> np.ndarray:
        """Compute PID control commands.
        
        Args:
            state: Full observation from CtrlAviary.
            target: Target XYZ position (3,).
            dt: Control timestep in seconds.
            
        Returns:
            Motor RPM commands (4,).
            
        Raises:
            ControllerError: If RPM values are non-finite.
        """
        self._dt = dt
        rpm, _, _ = self._controller.computeControlFromState(
            control_timestep=dt,
            state=state,
            target_pos=target,
        )
        
        if not np.isfinite(rpm).all():
            raise ControllerError("Non-finite motor command from PID controller")
        
        return rpm


class ControllerFactory:
    """Factory for creating controller instances."""
    
    _REGISTRY: dict[str, type[ControllerInterface]] = {
        "mock": MockController,
        "pid": PIDController,
    }
    
    @staticmethod
    def create(name: str, **params) -> ControllerInterface:
        """Create a controller instance by name.
        
        Args:
            name: Controller name (e.g., "pid", "mock").
            **params: Controller-specific parameters.
            
        Returns:
            Controller instance.
            
        Raises:
            ControllerError: If controller name is unknown.
        """
        if name not in ControllerFactory._REGISTRY:
            available = list(ControllerFactory._REGISTRY.keys())
            raise ControllerError(
                f"Unknown controller '{name}'. Available: {available}"
            )
        
        controller_class = ControllerFactory._REGISTRY[name]
        return controller_class(**params)
    
    @staticmethod
    def list_available() -> list[str]:
        """List all available controller names.
        
        Returns:
            List of controller names.
        """
        return list(ControllerFactory._REGISTRY.keys())
    
    @staticmethod
    def register(name: str, controller_class: type[ControllerInterface]) -> None:
        """Register a new controller type.
        
        Args:
            name: Controller name for lookup.
            controller_class: Controller class implementing ControllerInterface.
        """
        ControllerFactory._REGISTRY[name] = controller_class
