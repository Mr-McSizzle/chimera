"""Capture true PyBullet RGB frames with a native physics clock."""

from __future__ import annotations

import json
import platform
from dataclasses import asdict, dataclass
from importlib.metadata import distribution, version
from time import perf_counter
from typing import Any

import numpy as np
import pybullet as bullet

from chimera.vision.observation import COORDINATES, SCHEMA, CameraSequence


@dataclass(frozen=True)
class CameraConfig:
    """Perspective camera calibration and a fixed physics-grid capture rate."""

    width: int = 96
    height: int = 96
    camera_hz: int = 60
    vertical_fov_deg: float = 60.0
    near_m: float = 0.02
    far_m: float = 20.0

    def __post_init__(self) -> None:
        """Reject invalid dimensions, projection and model input rates."""
        if any(type(size) is not int or size < 2 for size in (self.width, self.height)):
            raise ValueError("Camera width and height must be integers of at least 2")
        if type(self.camera_hz) is not int or self.camera_hz < 50:
            raise ValueError("Camera rate must be at least 50 Hz for Flyvis v1")
        if not 0 < self.vertical_fov_deg < 180 or not 0 < self.near_m < self.far_m < np.inf:
            raise ValueError("Invalid camera FOV or clipping planes")

    def stride(self, physics_hz: int) -> int:
        """Return the exact number of physics steps between captures."""
        if type(physics_hz) is not int or physics_hz < self.camera_hz or physics_hz % self.camera_hz:
            raise ValueError("Camera rate must divide the physics rate")
        return physics_hz // self.camera_hz


class CameraRecorder:
    """Record RGB8 frames at positive integer multiples of the camera stride."""

    def __init__(self, config: CameraConfig, physics_hz: int, *, record_depth: bool = False) -> None:
        """Initialize calibration without stepping physics or opening a client."""
        self.config = config
        self.physics_hz = physics_hz
        self.stride = config.stride(physics_hz)
        self._projection = bullet.computeProjectionMatrixFOV(
            config.vertical_fov_deg, config.width / config.height, config.near_m, config.far_m
        )
        self._frames: list[np.ndarray] = []
        self._positions: list[np.ndarray] = []
        self._orientations: list[tuple[float, ...]] = []
        self._depth: list[np.ndarray] | None = [] if record_depth else None
        self.render_wall_s = 0.0

    def is_due(self, tick: int) -> bool:
        """Check whether this is the next scheduled capture tick."""
        return tick == (len(self._frames) + 1) * self.stride

    def capture(
        self, client: int, tick: int, xyz: np.ndarray, orientation_xyzw: tuple[float, ...]
    ) -> None:
        """Render one scheduled frame from a camera-to-world pose."""
        if not self.is_due(tick):
            raise ValueError("Camera capture is outside the next scheduled physics tick")
        rotation = np.array(bullet.getMatrixFromQuaternion(orientation_xyzw)).reshape(3, 3)
        view = bullet.computeViewMatrix(xyz, xyz + rotation[:, 0], rotation[:, 2])
        start = perf_counter()
        width, height, rgba, depth, _ = bullet.getCameraImage(
            width=self.config.width,
            height=self.config.height,
            viewMatrix=view,
            projectionMatrix=self._projection,
            renderer=bullet.ER_TINY_RENDERER,
            flags=bullet.ER_NO_SEGMENTATION_MASK,
            shadow=0,
            lightAmbientCoeff=1.0,
            lightDiffuseCoeff=0.0,
            lightSpecularCoeff=0.0,
            physicsClientId=client,
        )
        self.render_wall_s += perf_counter() - start
        self._frames.append(np.asarray(rgba, dtype=np.uint8).reshape(height, width, 4)[..., :3].copy())
        self._positions.append(xyz.copy())
        self._orientations.append(orientation_xyzw)
        if self._depth is not None:
            self._depth.append(np.asarray(depth, dtype=np.float32).reshape(height, width).copy())

    def depth_buffer(self) -> np.ndarray:
        """Return the optional native perspective depth buffer in RGB frame order."""
        if not self._depth:
            raise ValueError("No depth frames were recorded")
        return np.stack(self._depth)

    def sequence(self, provenance: dict[str, Any]) -> CameraSequence:
        """Package the captured frames and renderer provenance for offline consumers."""
        if not self._frames:
            raise ValueError("No scheduled camera frames were captured")
        upstream = distribution("gym-pybullet-drones")
        origin = json.loads(upstream.read_text("direct_url.json") or "{}")
        ticks = np.arange(1, len(self._frames) + 1, dtype=np.int64) * self.stride
        return CameraSequence(
            metadata={
                "schema": SCHEMA,
                "pixel_format": "RGB8",
                "projection": "perspective",
                "coordinates": COORDINATES,
                **asdict(self.config),
                "physics_hz": self.physics_hz,
                "renderer": "ER_TINY_RENDERER",
                "renderer_settings": {"shadow": False, "ambient": 1.0, "diffuse": 0.0, "specular": 0.0},
                "connection_mode": "DIRECT",
                "pybullet_version": version("pybullet"),
                "pybullet_api_version": bullet.getAPIVersion(),
                "platform": platform.platform(),
                "gym_pybullet_drones_version": upstream.version,
                "gym_pybullet_drones_commit": origin.get("vcs_info", {}).get("commit_id"),
                "provenance": provenance,
            },
            rgb=np.stack(self._frames),
            physics_tick=ticks,
            simulation_time_s=ticks / self.physics_hz,
            camera_world_xyz_m=np.array(self._positions, dtype=np.float64),
            camera_world_orientation_xyzw=np.array(self._orientations, dtype=np.float64),
        )
