"""Portable surgical experiment artifacts linked to existing CHIMERA reports."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from chimera.backend.experiments.artifacts import validate_camera_run
from chimera.neural.interventions import Intervention
from chimera.neural.observation import SCHEMA as OBSERVATION_SCHEMA, NeuralObservation

SCHEMA = "chimera.surgical-experiment/1.0"
CONDITIONS = ("intact", "sham", "intervened", "intact_restored", "intervened_repeat")


def digest(path: Path) -> str:
    """Hash an artifact without buffering its entire contents."""
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def reference(path: Path, base: Path, schema: str) -> dict:
    """Keep portable relative paths and content identities."""
    return {"path": os.path.relpath(path.resolve(), base.resolve()), "sha256": digest(path), "schema": schema}


def read_reference(base: Path, ref: dict) -> Path:
    """Verify a referenced local artifact before returning its path."""
    path = base / ref["path"]
    if digest(path) != ref["sha256"]:
        raise ValueError(f"Surgical artifact SHA-256 mismatch: {path}")
    return path


def write_json(path: Path, data: dict) -> None:
    """Require a new JSON destination to protect historical reports."""
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


@dataclass(frozen=True)
class SurgicalExperiment:
    """Versioned intervention record readable without torch or Flyvis."""

    path: Path
    record: dict

    def __post_init__(self) -> None:
        data = self.record
        if data["schema"] != SCHEMA or set(data["conditions"]) != set(CONDITIONS):
            raise ValueError("Unsupported or incomplete surgical experiment")
        config = Intervention.from_dict(data["intervention"])
        if config.mode != "clamp" or data["validation"]["status"] not in ("PASS", "FAIL"):
            raise ValueError("Invalid surgical experiment configuration or validation status")

    @classmethod
    def load(cls, path: Path) -> SurgicalExperiment:
        """Validate the manifest structure; referenced archives load on demand."""
        return cls(path, json.loads(path.read_text(encoding="utf-8")))

    def condition(self, name: str) -> NeuralObservation:
        """Verify activity, source clock, model identity and intervention metadata."""
        ref = self.record["conditions"][name]
        if ref["schema"] != OBSERVATION_SCHEMA:
            raise ValueError("Unsupported condition observation schema")
        result = NeuralObservation.load(read_reference(self.path.parent, ref))
        expected_mode = {
            "intact": "intact", "sham": "sham", "intervened": "clamp",
            "intact_restored": "intact", "intervened_repeat": "clamp",
        }[name]
        expected = Intervention.from_dict({**self.record["intervention"], "mode": expected_mode})
        if result.metadata["intervention"]["configuration"] != expected.to_dict():
            raise ValueError("Condition intervention disagrees with manifest")
        if (
            result.metadata["camera_archive_sha256"] != self.record["source_camera"]["sha256"]
            or result.metadata["model"] != self.record["model"]
            or result.metadata["frame_count"] != self.record["frame_count"]
        ):
            raise ValueError("Condition source, model or frame count disagrees with manifest")
        return result


def link_surgery(source_report: Path, manifest: Path, output_report: Path) -> None:
    """Create an augmented report copy, preserving original telemetry and references."""
    study = SurgicalExperiment.load(manifest)
    report = json.loads(source_report.read_text(encoding="utf-8"))
    if report["experiment_id"] != study.record["baseline_experiment_id"]:
        raise ValueError("Surgery belongs to a different baseline experiment")
    expected = read_reference(manifest.parent, study.record["source_experiment"])
    if expected.resolve() != source_report.resolve():
        raise ValueError("Surgery source report identity disagrees")
    intact = study.condition("intact")
    validate_camera_run(report, intact.metadata["camera"], len(intact.physics_tick))
    artifacts = report.setdefault("artifacts", {})
    for ref in artifacts.values():
        if isinstance(ref, dict) and "path" in ref:
            ref["path"] = os.path.relpath(source_report.resolve().parent / ref["path"], output_report.parent.resolve())
    artifacts["neural_surgery"] = reference(manifest, output_report.parent, SCHEMA)
    write_json(output_report, report)


def load_surgery(report_path: Path) -> SurgicalExperiment:
    """Resolve a surgical sidecar through CHIMERA's existing experiment report."""
    report = json.loads(report_path.read_text(encoding="utf-8"))
    ref = report["artifacts"]["neural_surgery"]
    if ref["schema"] != SCHEMA:
        raise ValueError("Unsupported surgery reference schema")
    study = SurgicalExperiment.load(read_reference(report_path.parent, ref))
    if study.record["baseline_experiment_id"] != report["experiment_id"]:
        raise ValueError("Surgical sidecar belongs to another experiment")
    return study
