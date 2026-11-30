"""Run the preregistered, offline Milestone 004A-R experiment."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

import matplotlib
import numpy as np
import torch

from chimera.neural.inference import DEFAULT_DATA_DIR, FlyvisInference
from chimera.neural.observation import NeuralObservation
from chimera.neural.spatial_readout import (
    CELL_TYPES, FEATURES, Threshold, calibrate, feature_traces, population_weights,
    probe_direction_map, retinotopic_indices, spatial_features, wilson_interval,
)
from chimera.vision.observation import FLYVIS_CONVERSION, CameraSequence, save_npz
from chimera.vision.recovery_stimuli import direction_probe, visual_trial

matplotlib.use("Agg")
from matplotlib import pyplot as plt

PROTOCOL = Path(__file__).resolve().parents[2] / "docs/milestone-004a-r-protocol.json"


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class Trial:
    """Small evaluation record referencing a preserved synthetic stimulus and response."""

    seed: int
    condition: str
    time_s: np.ndarray
    features: np.ndarray
    inference_s: float
    activity_sha256: str
    camera_path: Path
    population: np.ndarray


class Study:
    """Run one CPU model and freeze calibration before generating held-out trials."""

    def __init__(self, output: Path, protocol: dict, data_dir: Path) -> None:
        self.output = output
        self.protocol = protocol
        self.onset = protocol["onset_frame_index"]
        self.reference_frames = protocol["baseline_reference_frames"]
        self.hold = protocol["confirmation_frames"]
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        start = perf_counter()
        self.model = FlyvisInference(data_dir)
        self.model_load_s = perf_counter() - start
        if self.model.provenance["model_id"] != protocol["model_id"]:
            raise ValueError("Unexpected Flyvis model")
        self.indices = retinotopic_indices(self.model.node_type, self.model.node_uv, self.model.input_uv)
        from flyvis.utils.hex_utils import hex_to_pixel

        self.xy = np.column_stack(hex_to_pixel(*self.model.input_uv.T))
        self.xy /= np.abs(self.xy).max()

    def infer(self, sequence: CameraSequence) -> tuple[np.ndarray, str, float]:
        """Run the existing conversion and model API, retaining mapped T4/T5 responses."""
        luminance = sequence.to_flyvis_luminance(self.model.input_uv)
        start = perf_counter()
        activity = self.model.predict(luminance, dt_s=sequence.dt_s)
        inference_s = perf_counter() - start
        digest = hashlib.sha256(memoryview(activity)).hexdigest()
        return activity[:, self.indices], digest, inference_s

    def calibrate_directions(self) -> dict:
        """Measure each subtype's direction vector using polarity-matched edge probes."""
        angles = np.array(self.protocol["edge_probe_angles_degrees"])
        response = np.zeros((len(CELL_TYPES), len(angles)))
        central = np.linalg.norm(self.xy, axis=1) <= .45
        rows = []
        for contrast in self.protocol["edge_probe_signed_contrast"]:
            group = slice(0, 4) if contrast > 0 else slice(4, 8)
            for index, angle in enumerate(angles):
                sequence = direction_probe(self.protocol, int(angle), contrast)
                population, digest, elapsed = self.infer(sequence)
                baseline = population[self.onset - self.reference_frames:self.onset].mean(axis=0)
                change = np.maximum(population[self.onset:] - baseline, 0)
                response[group, index] = change[:, group][:, :, central].mean(axis=(0, 2))
                rows.append({
                    "angle_deg": int(angle), "contrast": contrast,
                    "full_activity_sha256": digest, "inference_wall_s": elapsed,
                })
        self.directions, self.scales, strengths = probe_direction_map(response, angles)
        directions = {
            "cell_types": list(CELL_TYPES),
            "angles_degrees": angles.tolist(),
            "response_by_subtype_and_angle": response.tolist(),
            "preferred_vectors_xy": self.directions.tolist(),
            "preferred_degrees": (
                np.rad2deg(np.arctan2(self.directions[:, 1], self.directions[:, 0])) % 360
            ).tolist(),
            "resultant_strength": strengths.tolist(),
            "response_scales": self.scales.tolist(),
            "probes": rows,
        }
        _write(self.output / "direction-probes.json", directions)
        fig, axes = plt.subplots(2, 4, figsize=(10, 5), subplot_kw={"projection": "polar"})
        for index, ax in enumerate(axes.flat):
            ax.plot(np.deg2rad(np.r_[angles, angles[0]]), np.r_[response[index], response[index, 0]])
            ax.set_title(CELL_TYPES[index])
        fig.suptitle("Polarity-matched moving-edge probes | mean positive model response")
        fig.tight_layout()
        fig.savefig(self.output / "direction-tuning.png", dpi=160)
        plt.close(fig)
        return directions

    def trial(self, seed: int, group_index: int, condition: str, split: str) -> Trial:
        """Generate, archive and infer a single seeded visual trial."""
        camera = visual_trial(self.protocol, seed, group_index, condition)
        name = f"{seed}-{condition}.npz"
        path = self.output / split / "stimuli" / name
        camera.save(path)
        population, digest, elapsed = self.infer(camera)
        features = feature_traces(
            population, camera.rgb, self.xy, self.directions, self.scales,
            self.onset, self.reference_frames,
        )
        if not np.isfinite(features).all():
            raise ValueError("Non-finite spatial readout")
        meta = {
            "schema": "chimera.spatial-readout-trial/1.0",
            "split": split, "seed": seed, "condition": condition, "feature_order": list(FEATURES),
            "cell_types": list(CELL_TYPES), "stimulus_sha256": _sha(path),
            "full_activity_sha256": digest, "inference_wall_s": elapsed,
            "conversion": FLYVIS_CONVERSION, "model_checkpoint_sha256": self.model.provenance["checkpoint_sha256"],
        }
        save_npz(
            self.output / split / "responses" / name,
            metadata_json=json.dumps(meta, allow_nan=False),
            physics_tick=camera.physics_tick, simulation_time_s=camera.simulation_time_s,
            t4_t5_activity=population, input_uv=self.model.input_uv, features=features,
        )
        return Trial(seed, condition, camera.simulation_time_s, features, elapsed, digest, path, population)

    def diagnostics(self, cases: list[tuple[str, CameraSequence, np.ndarray]], path: Path, onset: int) -> None:
        """Plot the baseline, mid-ramp image, retinotopic response and vector field."""
        fig, axes = plt.subplots(3, len(cases), figsize=(10, 9), squeeze=False, layout="constrained")
        frame = onset + 12
        fields = [
            spatial_features(population_weights(data, onset, self.reference_frames, self.scales),
                             self.xy, self.directions)
            for _, _, data in cases
        ]
        mass_max = max(field[3][frame].max() for field in fields)
        vector_max = max(np.linalg.norm(field[4][frame], axis=1).max() for field in fields)
        x, y = self.xy.T
        sample = np.arange(len(x))[::5]
        for col, ((name, camera, _), field) in enumerate(zip(cases, fields)):
            axes[0, col].imshow(camera.rgb[onset - 1])
            axes[0, col].set_title(f"{name} | baseline")
            axes[1, col].imshow(camera.rgb[frame])
            axes[1, col].set_title(f"{camera.simulation_time_s[frame]:.3f} s")
            scatter = axes[2, col].scatter(x, y, c=field[3][frame], s=8, cmap="viridis", vmin=0, vmax=mass_max)
            vectors = field[4][frame, sample] / max(vector_max, 1e-12)
            axes[2, col].quiver(x[sample], y[sample], vectors[:, 0], vectors[:, 1],
                                scale_units="xy", angles="xy", scale=9, color="black")
            axes[2, col].set_title("T4/T5 mass and direction")
            axes[2, col].set_aspect("equal")
            for ax in axes[:, col]:
                ax.set_axis_off()
        fig.colorbar(scatter, ax=axes[2, :], label="Subtype-scaled positive activity")
        fig.savefig(path, dpi=160)
        plt.close(fig)


def _metrics(trials: list[Trial], column: int, threshold: Threshold) -> dict:
    rows = []
    for trial in trials:
        indices = np.flatnonzero(threshold.flags(trial.features[:, column]))
        first = int(indices[0]) if len(indices) else None
        latency = float(trial.time_s[first] - trial.time_s[threshold.onset]) if first is not None else None
        rows.append({
            "seed": trial.seed, "condition": trial.condition, "detected": first is not None,
            "confirmation_simulation_s": float(trial.time_s[first]) if first is not None else None,
            "latency_simulation_s": latency,
            "sustained_peak": float(threshold.sustained(trial.features[:, column]).max()),
            "inference_wall_s": trial.inference_s,
        })
    positives = [r for r in rows if r["condition"] == "looming"]
    negatives = [r for r in rows if r["condition"] != "looming"]
    tp = sum(r["detected"] for r in positives)
    fp = sum(r["detected"] for r in negatives)
    groups = len({r["seed"] for r in negatives})
    groups_with_fp = len({r["seed"] for r in negatives if r["detected"]})
    latency = [r["latency_simulation_s"] for r in positives if r["detected"]]
    return {
        "true_positives": tp, "positives": len(positives), "false_positives": fp, "negatives": len(negatives),
        "detection_rate": tp / len(positives), "false_positive_rate": fp / len(negatives),
        "detection_wilson95": wilson_interval(tp, len(positives)),
        "groups_with_any_false_positive": groups_with_fp,
        "any_false_positive_group_wilson95": wilson_interval(groups_with_fp, groups),
        "median_true_positive_latency_simulation_s": float(np.median(latency)) if latency else None,
        "false_positives_by_condition": {
            condition: sum(r["detected"] for r in negatives if r["condition"] == condition)
            for condition in sorted({r["condition"] for r in negatives})
        },
        "trials": rows,
    }


def run(output: Path, prior: Path | None, data_dir: Path) -> None:
    """Run the registered protocol into a new directory."""
    start = perf_counter()
    output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    protocol_hash = _sha(PROTOCOL)
    if set(protocol["calibration_seeds"]) & set(protocol["held_out_seeds"]):
        raise ValueError("Calibration and held-out seeds overlap")
    (output / "protocol.json").write_bytes(PROTOCOL.read_bytes())
    study = Study(output, protocol, data_dir)
    directions = study.calibrate_directions()
    training = [
        study.trial(seed, index, condition, "calibration")
        for index, seed in enumerate(protocol["calibration_seeds"])
        for condition in protocol["conditions"]
    ]
    thresholds = [
        calibrate([t.features[:, column] for t in training if t.condition != "looming"],
                  protocol["gate"]["max_false_positive_rate"], study.onset, study.hold)
        for column in range(len(FEATURES))
    ]
    calibration = [_metrics(threshold=threshold, trials=training, column=column)
                   for column, threshold in enumerate(thresholds)]
    selected = max(range(3), key=lambda k: (
        calibration[k]["true_positives"], -calibration[k]["false_positives"],
    ))
    calibration_path = output / "calibration.json"
    _write(calibration_path, {
        "protocol_sha256": protocol_hash,
        "direction_probes_sha256": _sha(output / "direction-probes.json"),
        "selected_neural_feature": FEATURES[selected],
        "thresholds": dict(zip(FEATURES, map(asdict, thresholds))),
        "results": dict(zip(FEATURES, calibration)), "model": study.model.provenance,
    })
    calibration_sha = _sha(calibration_path)
    print(f"Frozen calibration selected {FEATURES[selected]}. Starting held-out trials.", flush=True)

    names = ("stationary", "translation", "looming")
    examples = [(t.condition, CameraSequence.load(t.camera_path), t.population)
                for name in names for t in training
                if t.seed == protocol["calibration_seeds"][0] and t.condition == name]
    study.diagnostics(examples, output / "fresh-calibration-spatial.png", study.onset)
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True, layout="constrained")
    for column, ax in enumerate(axes.flat):
        for t in training:
            if t.seed == protocol["calibration_seeds"][0] and t.condition in names:
                ax.plot(t.time_s, t.features[:, column], label=t.condition)
        ax.axvline((study.onset + 1) / protocol["fps"], color="black", linestyle=":", linewidth=1)
        ax.axhline(thresholds[column].value, color="gray", linestyle="--", linewidth=1)
        ax.set_title(FEATURES[column].replace("_", " "))
        ax.set_xlabel("Stimulus time (s)")
    axes[0, 0].legend()
    fig.savefig(output / "fresh-calibration-timecourses.png", dpi=160)
    plt.close(fig)

    prior_hashes = {}
    if prior is not None:
        cases = []
        for name in names:
            filename = f"c01-{name}.npz"
            path = prior / "observations" / filename
            observed = NeuralObservation.load(path)
            camera = CameraSequence.load(prior / "camera" / filename)
            if (
                observed.metadata["model"]["checkpoint_sha256"] != study.model.provenance["checkpoint_sha256"]
                or not np.array_equal(observed.node_index, study.model.node_index)
                or not np.array_equal(observed.node_type, study.model.node_type)
                or not np.array_equal(observed.physics_tick, camera.physics_tick)
                or observed.metadata["camera_archive_sha256"] != _sha(prior / "camera" / filename)
            ):
                raise ValueError("Prior observation does not match the model or archived camera")
            cases.append((name, camera, observed.activity[:, study.indices]))
        study.diagnostics(cases, output / "original-calibration-spatial.png", 12)
        for name in ("calibration.json", "evaluation.json", "diagnostics.json"):
            prior_hashes[name] = _sha(prior / name)

    testing = [
        study.trial(seed, index, condition, "held-out")
        for index, seed in enumerate(protocol["held_out_seeds"])
        for condition in protocol["conditions"]
    ]
    held_out = [_metrics(threshold=t, trials=testing, column=k) for k, t in enumerate(thresholds)]
    chosen = held_out[selected]
    gate = protocol["gate"]
    passed = (
        chosen["detection_rate"] >= gate["min_detection_rate"]
        and chosen["false_positive_rate"] <= gate["max_false_positive_rate"]
    )
    original = next(t for t in testing if t.condition == "looming")
    replay = study.trial(original.seed, 0, original.condition, "replay")
    assert original.activity_sha256 == replay.activity_sha256
    np.testing.assert_array_equal(original.population, replay.population)
    np.testing.assert_array_equal(original.features, replay.features)
    np.testing.assert_array_equal(
        thresholds[selected].flags(original.features[:, selected]),
        thresholds[selected].flags(replay.features[:, selected]),
    )
    timings = np.array([t.inference_s for t in training + testing])
    report = {
        "recommendation": "PASS" if passed else "FAIL",
        "gate": gate, "selected_neural_feature": FEATURES[selected],
        "protocol_sha256": protocol_hash, "calibration_sha256": calibration_sha,
        "prior_report_sha256": prior_hashes,
        "held_out_results": dict(zip(FEATURES, held_out)),
        "exact_replay": {"seed": original.seed, "condition": original.condition,
                         "full_activity_sha256": original.activity_sha256},
        "wall_time": {
            "model_load_s": study.model_load_s,
            "direction_probe_inference_total_s": sum(row["inference_wall_s"] for row in directions["probes"]),
            "trial_inference_median_s": float(np.median(timings)),
            "trial_inference_range_s": [float(timings.min()), float(timings.max())],
            "total_pipeline_s": perf_counter() - start,
        },
    }
    _write(output / "evaluation.json", report)
    print(f"{report['recommendation']}. Wrote {output / 'evaluation.json'}")


def main() -> None:
    """Run the spatial experiment with an optional read-only 004A source directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    args = parser.parse_args()
    run(args.output_dir, args.prior, args.data_dir)


if __name__ == "__main__":
    main()
