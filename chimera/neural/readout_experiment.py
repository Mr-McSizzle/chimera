"""Calibrate and evaluate the fixed 004A trials using the isolated Flyvis runtime."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from itertools import groupby
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from chimera.backend.experiments.artifacts import load_neural_observation
from chimera.neural.camera import process_camera
from chimera.neural.inference import DEFAULT_DATA_DIR, FlyvisInference
from chimera.neural.readout import (
    BASELINE_FRAMES,
    CALIBRATION_FPR_LIMIT,
    FEATURES,
    HELD_OUT_TPR_MIN,
    HOLD_FRAMES,
    NEURAL_FEATURES,
    Detector,
    calibrate,
    extract_features,
    save_readout,
)
from chimera.vision.observation import CameraSequence


@dataclass(frozen=True)
class Trial:
    """Small evaluation record; the original activity stays in its archive."""

    name: str
    provenance: dict
    camera_sha256: str
    simulation_time_s: np.ndarray
    features: np.ndarray
    inference_s: float

    @property
    def looming(self) -> bool:
        return self.provenance["condition"] == "looming"


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _evaluate(detector: Detector, trials: list[Trial]) -> dict:
    positives = [trial.looming for trial in trials]
    confirmed = []
    latencies = []
    rows = []
    column = FEATURES.index(detector.feature)
    for trial in trials:
        score, flags = detector.evaluate(trial.features[:, column])
        indices = np.flatnonzero(flags)
        detected = bool(len(indices))
        confirmed.append(detected)
        first_time = float(trial.simulation_time_s[indices[0]]) if detected else None
        onset = float(trial.simulation_time_s[trial.provenance["onset_frame_index"]])
        latency = first_time - onset if detected else None
        if trial.looming and detected:
            latencies.append(latency)
        rows.append({
            "trial": trial.name,
            "group": trial.provenance["group"],
            "condition": trial.provenance["condition"],
            "detected": detected,
            "first_confirmation_simulation_s": first_time,
            "latency_from_stimulus_onset_simulation_s": latency,
            "baseline_score_std": float(score[:BASELINE_FRAMES].std()),
            "post_baseline_peak": float(score[BASELINE_FRAMES:].max()),
        })
    positive = np.array(positives)
    flags = np.array(confirmed)
    nuisance = {}
    for condition, matches in groupby(
        sorted((r for r in rows if r["condition"] != "looming"), key=lambda r: r["condition"]),
        key=lambda r: r["condition"],
    ):
        detected = [row["detected"] for row in matches]
        nuisance[condition] = {"false_positives": sum(detected), "trials": len(detected)}
    return {
        "true_positives": int(flags[positive].sum()),
        "positive_trials": int(positive.sum()),
        "false_positives": int(flags[~positive].sum()),
        "negative_trials": int((~positive).sum()),
        "detection_rate": float(flags[positive].mean()),
        "false_positive_rate": float(flags[~positive].mean()),
        "median_true_positive_latency_simulation_s": float(np.median(latencies)) if latencies else None,
        "nuisance": nuisance,
        "trials": rows,
    }


def _process_split(
    files: list[Path], output: Path, model: FlyvisInference, detectors: dict[str, Detector] | None = None,
    calibration_sha: str | None = None,
) -> list[Trial]:
    trials = []
    for path in files:
        camera = CameraSequence.load(path)
        neural_path = output / "observations" / path.name
        observation = process_camera(path, neural_path, model=model)
        digest = observation.metadata["camera_archive_sha256"]
        features = extract_features(camera, observation, digest)
        trials.append(Trial(
            path.stem, camera.metadata["provenance"], digest, observation.simulation_time_s,
            features, observation.metadata["inference_wall_s_including_adaptation"],
        ))
        if detectors is not None:
            detector = detectors["selected"]
            save_readout(
                output / "readouts" / path.name, neural_path, observation, detector,
                features[:, FEATURES.index(detector.feature)], calibration_sha,
            )
    return trials


def _run(args: argparse.Namespace) -> None:
    start = perf_counter()
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((args.fixtures / "manifest.json").read_text(encoding="utf-8"))
    if manifest["design"] != "chimera.looming-fixtures/1.0":
        raise ValueError("Unsupported fixture manifest")
    splits = {"calibration": [], "held_out": []}
    groups: dict[str, str] = {}
    for name in manifest["files"]:
        if Path(name).name != name:
            raise ValueError("Expected fixture filenames in the manifest directory")
        path = args.fixtures / name
        camera = CameraSequence.load(path)
        source = camera.metadata["provenance"]
        if source["design"] != manifest["design"] or source["onset_frame_index"] != BASELINE_FRAMES:
            raise ValueError(f"Unexpected fixture design: {path}")
        group = source["group"]
        if groups.setdefault(group["name"], group["split"]) != group["split"]:
            raise ValueError("A matched group cannot appear in both splits")
        splits[group["split"]].append(path)

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    model_start = perf_counter()
    model = FlyvisInference(args.data_dir)
    model_load_s = perf_counter() - model_start

    training = _process_split(splits["calibration"], output, model)
    flags = np.array([trial.looming for trial in training])
    detectors = {
        feature: calibrate(feature, [t.features[:, column] for t in training], flags)
        for column, feature in enumerate(FEATURES)
    }
    cal_results = {key: _evaluate(detector, training) for key, detector in detectors.items()}
    selected = max(NEURAL_FEATURES, key=lambda key: (
        cal_results[key]["detection_rate"], -cal_results[key]["false_positive_rate"]
    ))
    calibration = {
        "fixture_design": manifest["design"],
        "feature_version": "chimera.neural-readout/1.0",
        "baseline_frames": BASELINE_FRAMES,
        "confirmation_frames": HOLD_FRAMES,
        "false_positive_limit": CALIBRATION_FPR_LIMIT,
        "selected_neural_feature": selected,
        "detectors": {key: asdict(detector) for key, detector in detectors.items()},
        "camera_sha256_by_calibration_trial": {t.name: t.camera_sha256 for t in training},
        "model": model.provenance,
    }
    calibration_path = output / "calibration.json"
    _write_json(calibration_path, calibration)
    calibration_sha = _digest(calibration_path)
    print(f"Calibration frozen. Selected {selected}. Running held-out trials.", flush=True)

    testing = _process_split(
        splits["held_out"], output, model, {"selected": detectors[selected]}, calibration_sha,
    )
    held_out = {key: _evaluate(detector, testing) for key, detector in detectors.items()}
    result = held_out[selected]
    passed = (
        result["detection_rate"] >= HELD_OUT_TPR_MIN
        and result["false_positive_rate"] <= CALIBRATION_FPR_LIMIT
    )

    # Reprocess the first held-out looming trial without changing its original.
    example = next(t for t in testing if t.looming)
    filename = f"{example.name}.npz"
    replay_path = output / "replay" / filename
    replay = process_camera(args.fixtures / filename, replay_path, model=model)
    original = output / "observations" / filename
    from chimera.neural.observation import NeuralObservation

    stored = NeuralObservation.load(original)
    np.testing.assert_array_equal(replay.activity, stored.activity)
    np.testing.assert_array_equal(replay.physics_tick, stored.physics_tick)
    features = extract_features(CameraSequence.load(args.fixtures / filename), replay, _digest(args.fixtures / filename))
    replay_readout = save_readout(
        output / "replay" / "readout.npz", replay_path, replay, detectors[selected],
        features[:, FEATURES.index(selected)], calibration_sha,
    )
    from chimera.neural.readout import NeuralReadout

    original_readout = NeuralReadout.load(output / "readouts" / filename)
    np.testing.assert_array_equal(replay_readout.score, original_readout.score)
    np.testing.assert_array_equal(replay_readout.detected, original_readout.detected)

    if args.experiment is not None:
        linked = load_neural_observation(args.experiment)
        report = json.loads(args.experiment.read_text(encoding="utf-8"))
        source = args.experiment.resolve().parent / report["artifacts"]["neural_observation"]["path"]
        hover = extract_features(CameraSequence.load(args.camera), linked, _digest(args.camera))
        save_readout(
            output / "unlabelled-experiment-readout.npz", source, linked, detectors[selected],
            hover[:, FEATURES.index(selected)], calibration_sha,
        )

    cost = np.array([t.inference_s for t in training + testing])
    report = {
        "calibration_sha256": calibration_sha,
        "selected_neural_feature": selected,
        "held_out_gate": {
            "minimum_detection_rate": HELD_OUT_TPR_MIN,
            "maximum_false_positive_rate": CALIBRATION_FPR_LIMIT,
            "passed": bool(passed),
        },
        "calibration_results": cal_results,
        "held_out_results": held_out,
        "exact_replay_trial": example.name,
        "unlabelled_experiment_readout": args.experiment is not None,
        "wall_time": {
            "model_load_s": model_load_s,
            "per_trial_inference_median_s": float(np.median(cost)),
            "per_trial_inference_min_s": float(cost.min()),
            "per_trial_inference_max_s": float(cost.max()),
            "total_inference_s": float(cost.sum()),
            "total_pipeline_s": perf_counter() - start,
        },
    }
    _write_json(output / "evaluation.json", report)
    print(f"Held-out neural gate passed={passed}. Wrote {output / 'evaluation.json'}")


def main() -> None:
    """Run calibration, held-out evaluation, and an optional saved-flight readout."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--data-dir", default=DEFAULT_DATA_DIR, type=Path)
    parser.add_argument("--experiment", type=Path)
    parser.add_argument("--camera", type=Path)
    args = parser.parse_args()
    if (args.experiment is None) != (args.camera is None):
        parser.error("--experiment and --camera must be supplied together")
    _run(args)


if __name__ == "__main__":
    main()
