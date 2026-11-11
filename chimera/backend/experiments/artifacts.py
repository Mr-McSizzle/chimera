"""Link offline neural observations to experiment JSON without a Flyvis dependency."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from chimera.neural.observation import SCHEMA, NeuralObservation


def validate_camera_run(
    report: dict[str, Any], camera: dict[str, Any], frame_count: int
) -> None:
    """Check camera identity, rates, and completeness against flight telemetry."""
    config = report["config"]
    provenance = camera["provenance"]
    expected = {
        "experiment_id": report["experiment_id"],
        "scenario": config["scenario_name"],
        "controller": config["controller_name"],
        "seed": config["random_seed"],
        "control_hz": config["control_hz"],
    }
    if provenance["source"] != "cf2x_body_camera" or any(
        provenance.get(key) != value for key, value in expected.items()
    ):
        raise ValueError("Camera provenance does not match this experiment")
    if camera["physics_hz"] != config["physics_hz"]:
        raise ValueError("Camera physics rate does not match this experiment")
    terminal_tick = report["telemetry"][-1]["time_s"] * camera["physics_hz"]
    stride = camera["physics_hz"] // camera["camera_hz"]
    if not math.isclose(terminal_tick, round(terminal_tick), abs_tol=1e-9, rel_tol=0):
        raise ValueError("Experiment terminal timestamp is off the physics grid")
    if frame_count != round(terminal_tick) // stride:
        raise ValueError("Camera recording is incomplete for this experiment")


def attach_neural_observation(report_path: Path, artifact_path: Path) -> None:
    """Atomically attach a completed neural archive by relative path and SHA-256."""
    if report_path.resolve() == artifact_path.resolve():
        raise ValueError("Experiment report and neural archive must use different paths")
    with artifact_path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        stream.seek(0)
        metadata = NeuralObservation.load(stream).metadata

    report = json.loads(report_path.read_text(encoding="utf-8"))
    validate_camera_run(report, metadata["camera"], metadata["frame_count"])
    report.setdefault("artifacts", {})["neural_observation"] = {
        "schema": SCHEMA,
        "path": os.path.relpath(artifact_path.resolve(), report_path.resolve().parent),
        "sha256": digest,
        "camera_archive_sha256": metadata["camera_archive_sha256"],
        "frame_count": metadata["frame_count"],
    }
    report_path = report_path.resolve()
    temporary = NamedTemporaryFile(mode="w", encoding="utf-8", dir=report_path.parent, delete=False)
    path = Path(temporary.name)
    try:
        with temporary:
            json.dump(report, temporary, allow_nan=False, indent=2)
            temporary.write("\n")
        path.chmod(report_path.stat().st_mode & 0o777)
        path.replace(report_path)
    finally:
        path.unlink(missing_ok=True)


def load_neural_observation(report_path: Path) -> NeuralObservation:
    """Resolve and verify a linked observation in the physics or Flyvis environment."""
    report = json.loads(report_path.read_text(encoding="utf-8"))
    reference = report["artifacts"]["neural_observation"]
    if reference["schema"] != SCHEMA:
        raise ValueError("Unsupported neural observation reference schema")
    path = report_path.resolve().parent / reference["path"]
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != reference["sha256"]:
            raise ValueError("Neural observation SHA-256 mismatch")
        stream.seek(0)
        result = NeuralObservation.load(stream)
    metadata = result.metadata
    if (
        metadata["frame_count"] != reference["frame_count"]
        or metadata["camera_archive_sha256"] != reference["camera_archive_sha256"]
    ):
        raise ValueError("Neural observation does not match its experiment reference")
    validate_camera_run(report, metadata["camera"], metadata["frame_count"])
    return result
