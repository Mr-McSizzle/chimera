"""Versioned Flyvis observations that can be read without Flyvis or PyBullet."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np

from chimera.vision.observation import SCHEMA as CAMERA_SCHEMA
from chimera.vision.observation import FLYVIS_CONVERSION, save_npz, validate_camera_clock

SCHEMA = "chimera.neural-observation/1.0"


@dataclass(frozen=True)
class NeuralObservation:
    """Frame-aligned luminance, model activity, and upstream node labels."""

    metadata: dict[str, Any]
    physics_tick: np.ndarray
    simulation_time_s: np.ndarray
    luminance: np.ndarray
    input_uv: np.ndarray
    activity: np.ndarray
    node_index: np.ndarray
    node_type: np.ndarray

    def __post_init__(self) -> None:
        """Validate layout, alignment, and numerical values at the archive boundary."""
        meta = self.metadata
        camera = meta["camera"]
        if (
            meta["schema"] != SCHEMA or camera["schema"] != CAMERA_SCHEMA
            or meta["camera_schema"] != CAMERA_SCHEMA or meta["inference_api"] != "1.0"
        ):
            raise ValueError("Unsupported neural observation schema, camera schema, or inference API")
        count = meta["frame_count"]
        if type(count) is not int or count < 1:
            raise ValueError("Neural observation requires at least one frame")
        validate_camera_clock(
            camera["physics_hz"], camera["camera_hz"], count,
            self.physics_tick, self.simulation_time_s,
        )
        if meta["dt_s"] != 1 / camera["camera_hz"]:
            raise ValueError("Neural interval disagrees with the camera rate")
        if meta["image_conversion"] != FLYVIS_CONVERSION:
            raise ValueError("Unsupported image conversion contract")
        model = meta["model"]
        if not all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in (
            meta["camera_archive_sha256"], model["archive_sha256"], model["checkpoint_sha256"]
        )):
            raise ValueError("Invalid camera or pretrained weight digest")
        if (
            self.luminance.shape != (count, 721) or self.luminance.dtype != np.float32
            or not np.isfinite(self.luminance).all()
            or self.luminance.min() < 0 or self.luminance.max() > 1
            or self.input_uv.shape != (721, 2) or not np.isfinite(self.input_uv).all()
        ):
            raise ValueError("Expected finite float32 luminance [frames, 721] in [0, 1] and input coordinates")
        node_count = model["node_count"]
        if (
            type(node_count) is not int or node_count < 1
            or self.activity.shape != (count, node_count) or self.activity.dtype != np.float32
            or not np.isfinite(self.activity).all()
        ):
            raise ValueError("Invalid Flyvis activity shape, dtype, or values")
        if (
            self.node_index.dtype.kind not in "iu"
            or not np.array_equal(self.node_index, np.arange(node_count))
            or self.node_type.shape != (node_count,) or self.node_type.dtype.kind != "U"
        ):
            raise ValueError("Invalid upstream node mapping")

    def save(self, path: Path, *, overwrite: bool = True) -> None:
        """Write the numeric arrays and JSON metadata without pickle."""
        arrays = {
            item.name: getattr(self, item.name) for item in fields(self) if item.name != "metadata"
        }
        save_npz(path, overwrite=overwrite, metadata_json=json.dumps(
            self.metadata, sort_keys=True, allow_nan=False
        ), **arrays)

    @classmethod
    def load(cls, path: Path | BinaryIO) -> NeuralObservation:
        """Load a versioned observation in either CHIMERA environment."""
        with np.load(path, allow_pickle=False) as data:
            metadata = json.loads(data["metadata_json"].item())
            arrays = {item.name: data[item.name] for item in fields(cls) if item.name != "metadata"}
        return cls(metadata=metadata, **arrays)
