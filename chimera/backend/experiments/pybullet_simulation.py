"""Step the Milestone 001 upstream physics through the experiment interface."""

from __future__ import annotations

from typing import Any

from gym_pybullet_drones.envs.CtrlAviary import CtrlAviary
from gym_pybullet_drones.utils.enums import DroneModel, Physics
import numpy as np
import pybullet as bullet

from chimera.backend.experiments.config import validate_rates
from chimera.backend.experiments.exceptions import SimulationError
from chimera.backend.experiments.simulation_interface import SimulationInterface
from chimera.simulation import CONTROL_HZ, PHYSICS_HZ


class PyBulletSimulation(SimulationInterface):
    """Single CF2X drone using CtrlAviary's rigid-body physics in DIRECT mode.

    The runner owns targets and landing motor cutoff. This adapter only resets
    and steps physics, returning the upstream 20-element state without synthesis.
    """

    def __init__(self, physics_hz: int = PHYSICS_HZ, control_hz: int = CONTROL_HZ) -> None:
        """Configure fixed rates without allocating a Bullet client yet."""
        validate_rates(physics_hz, control_hz)
        self.physics_hz = physics_hz
        self.control_hz = control_hz
        self._env: CtrlAviary | None = None
        self._seed: int | None = None

    def reset(self, start_pos: np.ndarray, seed: int) -> np.ndarray:
        """Reset the drone at the requested world position with an explicit seed."""
        position = np.asarray(start_pos, dtype=float)
        if position.shape != (3,) or not np.isfinite(position).all():
            raise SimulationError("Start position must be a finite XYZ vector")
        if type(seed) is not int or seed < 0:
            raise SimulationError("Seed must be a non-negative integer")
        self.close()
        self._seed = None
        try:
            self._env = CtrlAviary(
                drone_model=DroneModel.CF2X,
                initial_xyzs=position.reshape(1, 3),
                physics=Physics.PYB,
                pyb_freq=self.physics_hz,
                ctrl_freq=self.control_hz,
                gui=False,
                user_debug_gui=False,
            )
            observations, _ = self._env.reset(seed=seed)
            bullet.setPhysicsEngineParameter(
                deterministicOverlappingPairs=1,
                physicsClientId=self._env.getPyBulletClient(),
            )
            self._seed = seed
            return observations[0].copy()
        except Exception:
            self.close()
            raise

    def step(self, action: np.ndarray) -> tuple[np.ndarray, bool, bool]:
        """Apply four rotor RPMs for exactly one configured control interval."""
        if self._env is None:
            raise SimulationError("Reset PyBulletSimulation before stepping")
        rpm = np.asarray(action, dtype=float)
        if rpm.shape != (4,) or not np.isfinite(rpm).all():
            raise SimulationError("Motor command must contain four finite RPM values")
        observations, _, terminated, truncated, _ = self._env.step(rpm.reshape(1, 4))
        return observations[0].copy(), terminated, truncated

    def get_contact_state(self) -> bool:
        """Read drone-to-ground contacts from this adapter's Bullet client."""
        if self._env is None:
            raise SimulationError("Reset PyBulletSimulation before checking contacts")
        return bool(bullet.getContactPoints(
            bodyA=int(self._env.getDroneIds()[0]),
            bodyB=self._env.PLANE_ID,
            physicsClientId=self._env.getPyBulletClient(),
        ))

    def get_metadata(self) -> dict[str, Any]:
        """Report the selected physics, rates, and seed independently of user metadata."""
        return {
            **super().get_metadata(),
            "drone_model": DroneModel.CF2X.value,
            "physics": Physics.PYB.value,
            "connection_mode": "DIRECT",
            "physics_hz": self.physics_hz,
            "control_hz": self.control_hz,
            "seed": self._seed,
        }

    def close(self) -> None:
        """Release this adapter's client. Repeated close calls are safe."""
        if self._env is not None:
            try:
                if bullet.isConnected(self._env.getPyBulletClient()):
                    self._env.close()
            finally:
                self._env = None
