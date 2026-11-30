"""Conventional corridor detection from a calibrated renderer depth image."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from chimera.vision.observation import save_npz, validate_camera_clock

SCHEMA = "chimera.perspective-depth/1.0"
DEPTH_ROUNDING_TOLERANCE = float(np.finfo(np.float32).eps)


@dataclass(frozen=True)
class DepthSequence:
    """Native non-linear depth images and the calibration needed to decode them."""

    metadata: dict
    buffer: np.ndarray
    physics_tick: np.ndarray
    simulation_time_s: np.ndarray

    def __post_init__(self) -> None:
        meta = self.metadata
        if (
            meta["schema"] != SCHEMA or self.buffer.ndim != 3 or not len(self.buffer)
            or self.buffer.shape[1:] != (meta["height"], meta["width"])
            or self.buffer.dtype != np.float32 or not np.isfinite(self.buffer).all()
            or self.buffer.min() < -DEPTH_ROUNDING_TOLERANCE
            or self.buffer.max() > 1 + DEPTH_ROUNDING_TOLERANCE
        ):
            raise ValueError("Invalid renderer depth archive")
        if not 0 < meta["near_m"] < meta["far_m"] < np.inf or not 0 < meta["vertical_fov_deg"] < 180:
            raise ValueError("Invalid depth projection calibration")
        validate_camera_clock(
            meta["physics_hz"], meta["camera_hz"], len(self.buffer), self.physics_tick, self.simulation_time_s,
        )

    def save(self, path: Path) -> None:
        """Save depth without scene labels, object IDs, or world pose."""
        save_npz(
            path, metadata_json=json.dumps(self.metadata, sort_keys=True, allow_nan=False),
            depth_buffer=self.buffer, physics_tick=self.physics_tick, simulation_time_s=self.simulation_time_s,
        )

    @classmethod
    def load(cls, path: Path) -> DepthSequence:
        """Read an independently consumable depth sequence."""
        with np.load(path, allow_pickle=False) as data:
            return cls(
                json.loads(data["metadata_json"].item()), data["depth_buffer"],
                data["physics_tick"], data["simulation_time_s"],
            )


def corridor_support(sequence: DepthSequence, range_m: float) -> np.ndarray:
    """Count pixels inside a camera-frame corridor using only depth and intrinsics."""
    if not np.isfinite(range_m) or range_m <= 0:
        raise ValueError("Depth detector range must be positive and finite")
    meta = sequence.metadata
    near, far = meta["near_m"], meta["far_m"]
    height, width = sequence.buffer.shape[1:]
    depth = np.clip(sequence.buffer, 0, 1)
    forward = (near * far) / (far - (far - near) * depth)
    tan_half_fov = np.tan(np.deg2rad(meta["vertical_fov_deg"]) / 2)
    right_ray = (2 * (np.arange(width) + .5) - width) * tan_half_fov / height
    up_ray = (height - 2 * (np.arange(height) + .5)) * tan_half_fov / height
    inside = (
        (forward <= range_m)
        & (np.abs(forward * right_ray[None, None, :]) <= .24)
        & (np.abs(forward * up_ray[None, :, None]) <= .16)
    )
    return inside.sum(axis=(1, 2))


def first_confirmation(
    support: np.ndarray, timestamps: np.ndarray, pixels: int, hold_frames: int,
    approach_start_s: float, approach_end_s: float,
) -> float | None:
    """Find the first causal confirmation within the scripted approach window."""
    eligible = (
        (support >= pixels) & (timestamps >= approach_start_s) & (timestamps < approach_end_s)
    )
    if len(eligible) < hold_frames:
        return None
    sustained = np.lib.stride_tricks.sliding_window_view(eligible, hold_frames).all(axis=1)
    detected = np.flatnonzero(sustained)
    return float(timestamps[detected[0] + hold_frames - 1]) if len(detected) else None
