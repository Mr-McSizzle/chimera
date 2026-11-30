"""Step the Milestone 001 upstream physics through the experiment interface."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from gym_pybullet_drones.envs.CtrlAviary import CtrlAviary
from gym_pybullet_drones.utils.enums import DroneModel, Physics
import numpy as np
import pybullet as bullet

from chimera.backend.experiments.config import validate_rates
from chimera.backend.experiments.exceptions import SimulationError
from chimera.backend.experiments.safety import SafetyTrial
from chimera.backend.experiments.simulation_interface import SimulationInterface
from chimera.simulation import CONTROL_HZ, PHYSICS_HZ
from chimera.vision.capture import CameraConfig, CameraRecorder
from chimera.vision.depth import SCHEMA as DEPTH_SCHEMA
from chimera.vision.depth import DepthSequence

if TYPE_CHECKING:
    from chimera.backend.experiments.telemetry import ExperimentResult

CAMERA_MOUNT_XYZ_M = (0.07, 0.0, 0.02)


class _CameraAviary(CtrlAviary):
    """Observe completed substeps while leaving the upstream step loop in charge."""

    def __init__(
        self, camera: CameraRecorder | None, safety: SafetyTrial | None, **kwargs: Any,
    ) -> None:
        self._camera = camera
        self._safety = safety
        self._camera_tick = 0
        super().__init__(**kwargs)

    def _capture_if_due(self) -> None:
        if self._safety is not None and self._camera_tick > self._safety.last_truth_tick:
            self._safety.observe(self._camera_tick)
        if self._camera is not None and self._camera.is_due(self._camera_tick):
            position, orientation = bullet.getBasePositionAndOrientation(
                int(self.getDroneIds()[0]), physicsClientId=self.CLIENT
            )
            rotation = np.array(bullet.getMatrixFromQuaternion(orientation)).reshape(3, 3)
            camera_position = np.asarray(position) + rotation @ CAMERA_MOUNT_XYZ_M
            self._camera.capture(self.CLIENT, self._camera_tick, camera_position, orientation)

    def _physics(self, rpm: np.ndarray, nth_drone: int) -> None:
        # The previous Bullet substep has completed before this call.
        self._capture_if_due()
        super()._physics(rpm, nth_drone)
        self._camera_tick += 1

    def step(self, action: np.ndarray) -> tuple:
        """Capture a frame due at the final substep of this control interval."""
        result = super().step(action)
        self._capture_if_due()
        return result


class PyBulletSimulation(SimulationInterface):
    """Single CF2X drone using CtrlAviary's rigid-body physics in DIRECT mode.

    The runner owns targets and landing motor cutoff. This adapter only resets
    and steps physics, returning the upstream 20-element state without synthesis.
    """

    def __init__(
        self, physics_hz: int = PHYSICS_HZ, control_hz: int = CONTROL_HZ,
        *, camera: CameraConfig | None = None, safety: SafetyTrial | None = None,
    ) -> None:
        """Configure fixed rates without allocating a Bullet client yet."""
        validate_rates(physics_hz, control_hz)
        self.physics_hz = physics_hz
        self.control_hz = control_hz
        self._env: CtrlAviary | None = None
        self._seed: int | None = None
        self._camera_config = camera
        self.safety = safety
        if camera is not None:
            camera.stride(physics_hz)
        self.camera_recording: CameraRecorder | None = None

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
            env_options = dict(
                drone_model=DroneModel.CF2X,
                initial_xyzs=position.reshape(1, 3),
                physics=Physics.PYB,
                pyb_freq=self.physics_hz,
                ctrl_freq=self.control_hz,
                gui=False,
                user_debug_gui=False,
            )
            if self._camera_config is None and self.safety is None:
                self._env = CtrlAviary(**env_options)
            else:
                if self._camera_config is not None:
                    self.camera_recording = CameraRecorder(
                        self._camera_config, self.physics_hz, record_depth=self.safety is not None,
                    )
                self._env = _CameraAviary(self.camera_recording, self.safety, **env_options)
            observations, _ = self._env.reset(seed=seed)
            bullet.setPhysicsEngineParameter(
                deterministicOverlappingPairs=1,
                physicsClientId=self._env.getPyBulletClient(),
            )
            if self.safety is not None:
                self.safety.reset(
                    self._env.getPyBulletClient(), int(self._env.getDroneIds()[0]), seed, self.physics_hz,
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
            **({"obstacle_scene": self.safety.metadata()} if self.safety is not None and self._seed is not None else {}),
        }

    def close(self) -> None:
        """Release this adapter's client. Repeated close calls are safe."""
        if self._env is not None:
            try:
                if bullet.isConnected(self._env.getPyBulletClient()):
                    self._env.close()
            finally:
                self._env = None

    def save_camera(
        self, result: ExperimentResult, path: Path, *, depth_path: Path | None = None,
    ) -> None:
        """Export the RGB observation and optional separately calibrated depth."""
        recording = self.camera_recording
        if recording is None:
            raise ValueError("This experiment has no camera recording")
        config = result.config
        sequence = recording.sequence({
            "source": "cf2x_body_camera",
            "drone_model": "cf2x",
            "mount_xyz_body_m": list(CAMERA_MOUNT_XYZ_M),
            "experiment_id": result.experiment_id,
            "scenario": config.scenario_name,
            "controller": config.controller_name,
            "control_hz": config.control_hz,
            "seed": config.random_seed,
        })
        if depth_path is not None:
            depth = DepthSequence(
                {
                    **{key: sequence.metadata[key] for key in (
                        "width", "height", "vertical_fov_deg", "near_m", "far_m", "renderer",
                        "physics_hz", "camera_hz", "pybullet_version", "platform",
                    )},
                    "schema": DEPTH_SCHEMA, "experiment_id": result.experiment_id,
                },
                recording.depth_buffer(), sequence.physics_tick, sequence.simulation_time_s,
            )
            depth.save(depth_path)
        sequence.save(path)
