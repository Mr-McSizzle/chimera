"""Portable camera archive and Flyvis input conversion. Requires only NumPy."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any, BinaryIO

import numpy as np

SCHEMA = "chimera.camera/1.0"
COORDINATES = {
    "world": "PyBullet right-handed XYZ, Z up, meters",
    "camera": "+X forward, +Y left, +Z up",
    "orientation": "camera-to-world unit quaternion, XYZW",
    "raster": "top-left origin, rows down, columns right",
}
FLYVIS_CONVERSION = {
    "version": "chimera.rgb-to-flyvis/1.0",
    "lattice": "Flyvis axial coordinates in model input order",
    "projection": "isotropic fit in the central square",
    "sampling": "nearest pixel, round to even on ties",
    "rgb_luma_weights": [0.2126, 0.7152, 0.0722],
    "rgb_normalization_divisor": 255,
}


def save_npz(path: Path, *, overwrite: bool = True, **arrays: np.ndarray | str) -> None:
    """Publish a complete archive, optionally requiring a new destination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = NamedTemporaryFile(dir=path.parent, delete=False)
    temp_path = Path(temporary.name)
    try:
        with temporary:
            np.savez_compressed(temporary, **arrays)
        if overwrite:
            temp_path.replace(path)
        else:
            path.hardlink_to(temp_path)
    finally:
        temp_path.unlink(missing_ok=True)


def validate_camera_clock(
    physics_hz: int, camera_hz: int, frame_count: int,
    physics_tick: np.ndarray, simulation_time_s: np.ndarray,
) -> None:
    """Check the native clock shared by the camera and neural archives."""
    if (
        type(physics_hz) is not int or type(camera_hz) is not int
        or camera_hz < 50 or physics_hz % camera_hz or physics_hz < camera_hz
    ):
        raise ValueError("Camera rate must be at least 50 Hz and divide the physics rate")
    expected_ticks = np.arange(1, frame_count + 1) * (physics_hz // camera_hz)
    if physics_tick.dtype.kind not in "iu" or not np.array_equal(physics_tick, expected_ticks):
        raise ValueError("Expected consecutive camera samples on the native physics grid")
    if not np.array_equal(simulation_time_s, expected_ticks / physics_hz):
        raise ValueError("Simulation timestamps disagree with the physics ticks")


@dataclass(frozen=True)
class CameraSequence:
    """RGB frames and their sampling times and poses in a versioned archive."""

    metadata: dict[str, Any]
    rgb: np.ndarray
    physics_tick: np.ndarray
    simulation_time_s: np.ndarray
    camera_world_xyz_m: np.ndarray
    camera_world_orientation_xyzw: np.ndarray

    def __post_init__(self) -> None:
        """Check the schema, frame layout and exact native sampling schedule."""
        meta = self.metadata
        if meta["schema"] != SCHEMA or meta["pixel_format"] != "RGB8":
            raise ValueError("Unsupported camera schema or pixel format")
        if meta["projection"] != "perspective" or meta["coordinates"] != COORDINATES:
            raise ValueError("Unsupported camera projection or coordinate convention")
        if (
            not 0 < meta["vertical_fov_deg"] < 180
            or not 0 < meta["near_m"] < meta["far_m"] < np.inf
        ):
            raise ValueError("Invalid camera calibration")
        if any(type(size) is not int or size < 2 for size in (meta["height"], meta["width"])):
            raise ValueError("Invalid camera dimensions")
        if self.rgb.ndim != 4 or self.rgb.dtype != np.uint8 or not len(self.rgb):
            raise ValueError("Expected nonempty uint8 RGB frames")
        count = len(self.rgb)
        if self.rgb.shape != (count, meta["height"], meta["width"], 3):
            raise ValueError("Frame dimensions do not match camera metadata")
        validate_camera_clock(
            meta["physics_hz"], meta["camera_hz"], count, self.physics_tick, self.simulation_time_s
        )
        if self.camera_world_xyz_m.shape != (count, 3) or not np.isfinite(
            self.camera_world_xyz_m
        ).all():
            raise ValueError("Invalid camera positions")
        rotations = self.camera_world_orientation_xyzw
        if rotations.shape != (count, 4) or not np.allclose(
            np.linalg.norm(rotations, axis=1), 1.0, atol=1e-6
        ):
            raise ValueError("Invalid camera orientations")

    @property
    def dt_s(self) -> float:
        """Return the native camera interval, suitable for Flyvis inference v1."""
        return 1.0 / self.metadata["camera_hz"]

    def save(self, path: Path) -> None:
        """Write a self-contained NPZ atomically, with no pickle objects."""
        save_npz(
            path,
            metadata_json=json.dumps(self.metadata, sort_keys=True, allow_nan=False),
            rgb=self.rgb,
            physics_tick=self.physics_tick,
            simulation_time_s=self.simulation_time_s,
            camera_world_xyz_m=self.camera_world_xyz_m,
            camera_world_orientation_xyzw=self.camera_world_orientation_xyzw,
        )

    @classmethod
    def load(cls, path: Path | BinaryIO) -> CameraSequence:
        """Load and validate a camera archive in either Python environment."""
        with np.load(path, allow_pickle=False) as data:
            return cls(
                json.loads(data["metadata_json"].item()),
                data["rgb"],
                data["physics_tick"],
                data["simulation_time_s"],
                data["camera_world_xyz_m"],
                data["camera_world_orientation_xyzw"],
            )

    def to_flyvis_luminance(self, input_uv: np.ndarray) -> np.ndarray:
        """Sample normalized Rec.709 luma in the model's supplied 721-column order."""
        uv = np.asarray(input_uv, dtype=np.float64)
        if uv.shape != (721, 2) or not np.isfinite(uv).all():
            raise ValueError("Expected finite Flyvis input coordinates with shape (721, 2)")

        # Flyvis's default planar axial-coordinate convention.
        u, v = uv.T
        x, y = 1.5 * v, -np.sqrt(3) * (u + v / 2)
        _, height, width, _ = self.rgb.shape
        extent = max(np.abs(x).max(), np.abs(y).max())
        if extent == 0:
            raise ValueError("Flyvis input lattice has no spatial extent")
        scale = (min(height, width) - 1) / (2 * extent)
        columns = np.rint((width - 1) / 2 + scale * x).astype(int)
        rows = np.rint((height - 1) / 2 - scale * y).astype(int)
        rgb = self.rgb[:, rows, columns]
        weights = np.array(FLYVIS_CONVERSION["rgb_luma_weights"], dtype=np.float32)
        divisor = np.float32(FLYVIS_CONVERSION["rgb_normalization_divisor"])
        return np.clip((rgb @ weights) / divisor, 0, 1)
