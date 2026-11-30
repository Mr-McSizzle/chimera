"""Prespecified features, calibration, and portable readout artifacts."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from chimera.neural.observation import NeuralObservation
from chimera.vision.observation import (
    FLYVIS_CONVERSION,
    CameraSequence,
    save_npz,
    validate_camera_clock,
)

SCHEMA = "chimera.neural-readout/1.0"
NEURAL_FEATURES = ("t4_change", "t5_change", "all_node_change", "t4_t5_recruitment")
FEATURES = (*NEURAL_FEATURES, "image_change", "image_expansion")
BASELINE_FRAMES = 12
HOLD_FRAMES = 3
CALIBRATION_FPR_LIMIT = 0.10
HELD_OUT_TPR_MIN = 0.75


def extract_features(
    camera: CameraSequence, observation: NeuralObservation, camera_sha256: str,
) -> np.ndarray:
    """Compute six causal frame features and subtract their initial means."""
    if (
        camera_sha256 != observation.metadata["camera_archive_sha256"]
        or not np.array_equal(camera.physics_tick, observation.physics_tick)
        or not np.array_equal(camera.simulation_time_s, observation.simulation_time_s)
    ):
        raise ValueError("Camera archive does not match the neural observation")
    if len(camera.rgb) < BASELINE_FRAMES + HOLD_FRAMES:
        raise ValueError("Readout requires twelve baseline frames and three later frames")

    activity = observation.activity
    delta = np.abs(np.diff(activity, axis=0, prepend=activity[:1]))
    labels = observation.node_type
    t4 = np.isin(labels, ("T4a", "T4b", "T4c", "T4d"))
    t5 = np.isin(labels, ("T5a", "T5b", "T5c", "T5d"))
    if not t4.any() or not t5.any():
        raise ValueError("Expected the documented Flyvis T4 and T5 populations")

    weights = np.array(FLYVIS_CONVERSION["rgb_luma_weights"], dtype=np.float32)
    luma = (camera.rgb @ weights) / np.float32(FLYVIS_CONVERSION["rgb_normalization_divisor"])
    luma_delta = np.abs(np.diff(luma, axis=0, prepend=luma[:1]))
    contrast = np.abs(luma - np.median(luma, axis=(1, 2), keepdims=True))
    raw = np.column_stack((
        delta[:, t4].mean(axis=1),
        delta[:, t5].mean(axis=1),
        delta.mean(axis=1),
        (delta[:, t4 | t5] > .01).mean(axis=1),
        luma_delta.mean(axis=(1, 2)),
        (contrast > .04).mean(axis=(1, 2)),
    ))
    return raw - raw[:BASELINE_FRAMES].mean(axis=0)


def _confirmation_scores(trace: np.ndarray) -> np.ndarray:
    """Return the lowest score in each consecutive three-frame window."""
    return np.lib.stride_tricks.sliding_window_view(trace[BASELINE_FRAMES:], HOLD_FRAMES).min(axis=-1)


@dataclass(frozen=True)
class Detector:
    """A calibration-derived threshold in baseline-subtracted, scaled units."""

    feature: str
    scale: float
    threshold: float

    def __post_init__(self) -> None:
        if self.feature not in FEATURES or not np.isfinite(self.scale) or self.scale <= 0:
            raise ValueError("Invalid detector feature or scale")
        if not np.isfinite(self.threshold):
            raise ValueError("Detector threshold must be finite")

    def evaluate(self, trace: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return normalized scores and causal three-frame confirmation flags."""
        scores = trace / self.scale
        flags = np.zeros(len(scores), dtype=bool)
        flags[BASELINE_FRAMES + HOLD_FRAMES - 1:] = _confirmation_scores(scores) >= self.threshold
        return scores, flags


def calibrate(feature: str, traces: list[np.ndarray], looming: np.ndarray) -> Detector:
    """Maximize calibration sensitivity under the prespecified false-positive limit."""
    if looming.dtype != bool or looming.shape != (len(traces),) or not looming.any() or looming.all():
        raise ValueError("Calibration requires positive and negative trials")
    peaks = np.array([_confirmation_scores(trace).max() for trace in traces])
    scale = float(max(np.median(np.abs(peaks[~looming])), 1e-6))
    normalized = peaks / scale
    levels = np.unique(normalized)
    # Include the all-negative operating point. The threshold always has a
    # deterministic tie break, with higher thresholds preferred.
    thresholds = [*list((levels[:-1] + levels[1:]) / 2), np.nextafter(levels[-1], np.inf)]
    best = (0.0, 0.0, float(thresholds[-1]))
    for threshold in thresholds:
        detected = normalized >= threshold
        false_positive = float(detected[~looming].mean())
        if false_positive <= CALIBRATION_FPR_LIMIT:
            rank = (float(detected[looming].mean()), -false_positive, float(threshold))
            best = max(best, rank)
    return Detector(feature, scale, best[2])


@dataclass(frozen=True)
class NeuralReadout:
    """Versioned score series with a content-addressed 003C source reference."""

    metadata: dict[str, Any]
    physics_tick: np.ndarray
    simulation_time_s: np.ndarray
    score: np.ndarray
    detected: np.ndarray

    def __post_init__(self) -> None:
        """Validate the feature, source reference, frame clock, and confirmation flags."""
        meta = self.metadata
        if meta["schema"] != SCHEMA:
            raise ValueError("Unsupported neural readout schema")
        if meta["baseline_frames"] != BASELINE_FRAMES or meta["hold_frames"] != HOLD_FRAMES:
            raise ValueError("Unsupported readout baseline or confirmation policy")
        source = meta["source"]
        if not source["neural_path"] or Path(source["neural_path"]).is_absolute():
            raise ValueError("Expected a source path relative to the readout archive")
        if not all(re.fullmatch(r"[0-9a-f]{64}", value) for value in (
            meta["calibration_sha256"], source["neural_sha256"], source["camera_archive_sha256"]
        )):
            raise ValueError("Invalid readout provenance digest")
        Detector(**meta["detector"])
        count = len(self.physics_tick)
        if count < BASELINE_FRAMES + HOLD_FRAMES:
            raise ValueError("Readout is too short for the baseline and confirmation")
        validate_camera_clock(
            meta["physics_hz"], meta["camera_hz"], count, self.physics_tick, self.simulation_time_s,
        )
        if self.score.shape != (count,) or not np.isfinite(self.score).all():
            raise ValueError("Invalid neural readout scores")
        if self.detected.shape != (count,) or self.detected.dtype != np.bool_:
            raise ValueError("Invalid neural readout decisions")
        expected = np.zeros(count, dtype=bool)
        expected[BASELINE_FRAMES + HOLD_FRAMES - 1:] = (
            _confirmation_scores(self.score) >= meta["detector"]["threshold"]
        )
        if not np.array_equal(expected, self.detected):
            raise ValueError("Readout decisions disagree with the threshold and hold rule")

    def save(self, path: Path) -> None:
        """Write the scores, times, decisions, and source metadata."""
        save_npz(
            path, metadata_json=json.dumps(self.metadata, sort_keys=True, allow_nan=False),
            physics_tick=self.physics_tick, simulation_time_s=self.simulation_time_s,
            score=self.score, detected=self.detected,
        )

    @classmethod
    def load(cls, path: Path) -> NeuralReadout:
        """Read a portable score archive without Torch."""
        with np.load(path, allow_pickle=False) as data:
            return cls(
                json.loads(data["metadata_json"].item()), data["physics_tick"],
                data["simulation_time_s"], data["score"], data["detected"],
            )

    def verify_source(self, path: Path) -> None:
        """Verify the recorded 003C archive and its matching frame clock."""
        source = self.metadata["source"]
        with (path.parent / source["neural_path"]).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != source["neural_sha256"]:
                raise ValueError("Readout neural source SHA-256 mismatch")
            stream.seek(0)
            observation = NeuralObservation.load(stream)
        if (
            observation.metadata["schema"] != source["neural_schema"]
            or observation.metadata["camera_archive_sha256"] != source["camera_archive_sha256"]
            or observation.metadata["camera"]["provenance"].get("experiment_id") != source["experiment_id"]
            or not np.array_equal(observation.physics_tick, self.physics_tick)
            or not np.array_equal(observation.simulation_time_s, self.simulation_time_s)
        ):
            raise ValueError("Readout clock or provenance disagrees with its source")


def save_readout(
    path: Path, neural_path: Path, observation: NeuralObservation, detector: Detector,
    trace: np.ndarray, calibration_sha256: str,
) -> NeuralReadout:
    """Apply one frozen detector and link the output to its source archive."""
    if path.resolve() == neural_path.resolve():
        raise ValueError("Readout cannot overwrite its neural source")
    with neural_path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    score, detected = detector.evaluate(trace)
    camera = observation.metadata["camera"]
    result = NeuralReadout(
        {
            "schema": SCHEMA,
            "detector": asdict(detector),
            "calibration_sha256": calibration_sha256,
            "baseline_frames": BASELINE_FRAMES,
            "hold_frames": HOLD_FRAMES,
            "physics_hz": camera["physics_hz"],
            "camera_hz": camera["camera_hz"],
            "source": {
                "neural_path": os.path.relpath(neural_path.resolve(), path.resolve().parent),
                "neural_sha256": digest,
                "neural_schema": observation.metadata["schema"],
                "camera_archive_sha256": observation.metadata["camera_archive_sha256"],
                "experiment_id": camera["provenance"].get("experiment_id"),
            },
        },
        observation.physics_tick, observation.simulation_time_s, score, detected,
    )
    result.save(path)
    return result
