"""Evaluate the bounded obstacle scenario and an independent depth-image detector."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.pybullet_simulation import PyBulletSimulation
from chimera.backend.experiments.runner import ExperimentRunner
from chimera.backend.experiments.safety import (
    APPROACH_END_S, APPROACH_START_S, ORACLE_TRIGGER_M, PHYSICS_GATE, POSITIVE_CASES, SCENARIO,
    SLOWDOWN_S, TRUTH_REFERENCE_M, SafetyTrial,
)
from chimera.vision.capture import CameraConfig
from chimera.vision.depth import DepthSequence, corridor_support, first_confirmation
from chimera.vision.observation import save_npz

PROTOCOL = Path(__file__).resolve().parents[3] / "docs/milestone-004b-protocol.json"


@dataclass(frozen=True)
class RecordedTrial:
    """Report reference and the depth archive to score independently."""

    case: str
    path: Path
    report: dict
    total_wall_s: float
    render_wall_s: float


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _run_flight(path: Path, case: str, seed: int, *, oracle: bool = True) -> RecordedTrial:
    path.mkdir(parents=True, exist_ok=False)
    start = perf_counter()
    config = ExperimentConfig(SCENARIO, "pid", seed, path / "flight.json")
    sim = PyBulletSimulation(
        camera=CameraConfig() if oracle else None, safety=SafetyTrial(case, oracle_enabled=oracle),
    )
    result = ExperimentRunner(config, sim).run()
    if oracle:
        sim.save_camera(result, path / "camera.npz", depth_path=path / "depth.npz")
    print(f"{case} seed={seed} oracle={oracle}: {'PASS' if result.success else 'FAIL'}", flush=True)
    return RecordedTrial(
        case, path, result.to_dict(), perf_counter() - start,
        sim.camera_recording.render_wall_s if sim.camera_recording is not None else 0.,
    )


def _score(sequence: DepthSequence, range_m: float, pixels: int, hold: int) -> tuple[dict, np.ndarray]:
    # This function sees only raster depth, intrinsics and the scripted timing window.
    start = perf_counter()
    support = corridor_support(sequence, range_m)
    confirmation = first_confirmation(
        support, sequence.simulation_time_s, pixels, hold, APPROACH_START_S, APPROACH_END_S,
    )
    return {
        "confirmation_simulation_s": confirmation,
        "detector_wall_s": perf_counter() - start,
    }, support


def _metrics(rows: list[dict]) -> dict:
    positives = [row for row in rows if row["in_path_collision_box"]]
    negatives = [row for row in rows if not row["in_path_collision_box"]]
    tp = sum(row["confirmation_simulation_s"] is not None for row in positives)
    fp = sum(row["confirmation_simulation_s"] is not None for row in negatives)
    latencies = [row["latency_from_truth_simulation_s"] for row in positives
                 if row["latency_from_truth_simulation_s"] is not None]
    return {
        "true_positives": tp, "positive_trials": len(positives), "misses": len(positives) - tp,
        "false_alarms": fp, "negative_trials": len(negatives),
        "detection_rate": tp / len(positives), "false_alarm_rate": fp / len(negatives),
        "median_latency_from_truth_simulation_s": float(np.median(latencies)) if latencies else None,
        "trials": rows,
    }


def _evaluate(
    trials: list[RecordedTrial], range_m: float, pixels: int, hold: int, *, save_traces: bool = False,
) -> dict:
    rows = []
    for trial in trials:
        sequence = DepthSequence.load(trial.path / "depth.npz")
        row, support = _score(sequence, range_m, pixels, hold)
        # Truth is joined only after independent image scoring.
        truth = trial.report["metrics"]["obstacle_safety"]["truth_reference_simulation_s"]
        confirmation = row["confirmation_simulation_s"]
        row.update({
            "case": trial.case,
            "seed": trial.report["config"]["random_seed"],
            "in_path_collision_box": trial.case in POSITIVE_CASES,
            "truth_reference_simulation_s": truth,
            "latency_from_truth_simulation_s": confirmation - truth
            if truth is not None and confirmation is not None else None,
            "physics_report": str(trial.path / "flight.json"),
            "render_wall_s": trial.render_wall_s, "flight_and_archive_wall_s": trial.total_wall_s,
        })
        if save_traces:
            save_npz(
                trial.path / "depth-support.npz",
                metadata_json=json.dumps({
                    "schema": "chimera.depth-corridor-support/1.0", "range_m": range_m,
                    "pixel_support": pixels, "confirmation_frames": hold,
                    "depth_archive_sha256": _digest(trial.path / "depth.npz"),
                }),
                support=support, physics_tick=sequence.physics_tick,
                simulation_time_s=sequence.simulation_time_s,
            )
        rows.append(row)
    return _metrics(rows)


def _digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def run_study(output: Path) -> None:
    """Freeze depth settings on calibration before running the held-out flights."""
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    for key, expected in (
        ("truth_reference_clearance_m", TRUTH_REFERENCE_M),
        ("oracle_trigger_clearance_m", ORACLE_TRIGGER_M),
        ("oracle_slowdown_s", SLOWDOWN_S),
        ("physics_gate", PHYSICS_GATE),
    ):
        if protocol[key] != expected:
            raise ValueError(f"Protocol disagrees with implemented {key}")
    (output / "protocol.json").write_bytes(PROTOCOL.read_bytes())
    hold = protocol["depth_confirmation_frames"]
    calibration = [_run_flight(output / "calibration" / case, case, seed)
                   for case, seed in protocol["calibration"].items()]
    candidates = []
    for range_m in protocol["depth_range_candidates_m"]:
        for pixels in protocol["depth_pixel_support_candidates"]:
            result = _evaluate(calibration, range_m, pixels, hold)
            candidates.append({"range_m": range_m, "pixels": pixels, "result": result})
    feasible = [entry for entry in candidates
                if entry["result"]["false_alarms"] <= protocol["calibration_false_alarm_cap"]]
    if not feasible:
        raise RuntimeError("No depth setting met the frozen calibration false-alarm cap")
    selected = max(feasible, key=lambda entry: (
        entry["result"]["true_positives"], -entry["result"]["false_alarms"],
        -(entry["result"]["median_latency_from_truth_simulation_s"]
          if entry["result"]["median_latency_from_truth_simulation_s"] is not None else np.inf),
        entry["pixels"],
    ))
    calibration_path = output / "calibration.json"
    _write(calibration_path, {
        "protocol_sha256": _digest(PROTOCOL), "confirmation_frames": hold, "selected": selected,
        "candidates": candidates,
    })
    print(f"Frozen depth settings: {selected['range_m']} m, {selected['pixels']} pixels.", flush=True)
    held_out = [_run_flight(output / "held-out" / case, case, seed)
                for case, seed in protocol["held_out"].items()]
    result = _evaluate(held_out, selected["range_m"], selected["pixels"], hold, save_traces=True)
    perception_gate = protocol["perception_gate"]
    physics = []
    for trial in held_out:
        measured = trial.report["metrics"]["obstacle_safety"]
        intervention = measured["intervention_simulation_s"] is not None
        physics.append({
            "case": trial.case, "passed": trial.report["success"] and intervention == (trial.case in POSITIVE_CASES),
            "false_intervention": intervention and trial.case not in POSITIVE_CASES,
            "metrics": {key: value for key, value in measured.items() if key != "target_trace"},
        })
    unshielded = _run_flight(output / "unshielded", **protocol["unshielded_control"], oracle=False)
    _write(output / "evaluation.json", {
        "calibration_sha256": _digest(calibration_path),
        "physics_gate_passed": all(row["passed"] for row in physics),
        "physics_trials": physics,
        "perception_gate_passed": (
            result["detection_rate"] >= perception_gate["minimum_detection_rate"]
            and result["false_alarm_rate"] <= perception_gate["maximum_false_alarm_rate"]
        ),
        "perception": result,
        "unshielded_collision_control": unshielded.report["metrics"]["obstacle_safety"],
    })
    print(f"Wrote {output / 'evaluation.json'}")


def main() -> None:
    """Run the fixed simulation-only safety and sensing benchmark."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    run_study(args.output_dir)


if __name__ == "__main__":
    main()
