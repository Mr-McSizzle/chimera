"""Compare synchronized Flyvis observations with the frozen depth study offline."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from chimera.backend.experiments.artifacts import load_neural_observation
from chimera.vision.observation import save_npz

# Contrast physical clearance with an optically similar noncolliding control.
CASES = ("solid_dim", "near_decoy")
T5_TYPES = ("T5a", "T5b", "T5c", "T5d")


def _sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def compare(study: Path, output: Path) -> None:
    """Record descriptive associations on shared camera ticks, with no policy input."""
    evaluation = json.loads((study / "evaluation.json").read_text(encoding="utf-8"))
    by_case = {row["case"]: row for row in evaluation["perception"]["trials"]}
    output.mkdir(parents=True, exist_ok=False)
    results = {}
    for case in CASES:
        trial = study / "held-out" / case
        report_path = trial / "flight.json"
        observation = load_neural_observation(report_path)
        meta = observation.metadata
        if meta["camera_archive_sha256"] != _sha(trial / "camera.npz"):
            raise ValueError("Neural observation came from a different camera archive")
        with np.load(trial / "depth-support.npz", allow_pickle=False) as data:
            depth_meta = json.loads(data["metadata_json"].item())
            support = data["support"]
            if depth_meta["depth_archive_sha256"] != _sha(trial / "depth.npz"):
                raise ValueError("Depth-support trace came from a different depth archive")
            np.testing.assert_array_equal(observation.physics_tick, data["physics_tick"])
            np.testing.assert_array_equal(observation.simulation_time_s, data["simulation_time_s"])
        t5 = observation.activity[:, np.isin(observation.node_type, T5_TYPES)]
        delta = np.abs(np.diff(t5, axis=0, prepend=t5[:1])).mean(axis=1)
        time_s = observation.simulation_time_s
        approach = (time_s >= 4) & (time_s < 10)
        x, y = delta[approach], support[approach]
        correlation = float(np.corrcoef(x, y)[0, 1]) if x.std() > 0 and y.std() > 0 else None
        report = json.loads(report_path.read_text(encoding="utf-8"))
        metrics = report["metrics"]["obstacle_safety"]
        results[case] = {
            "experiment_id": report["experiment_id"],
            "frame_count": len(time_s), "activity_shape": list(observation.activity.shape),
            "inference_wall_s_including_adaptation": meta["inference_wall_s_including_adaptation"],
            "depth_perception_gate_passed": evaluation["perception_gate_passed"],
            "depth_confirmation_simulation_s": by_case[case]["confirmation_simulation_s"],
            "oracle_intervention_simulation_s": metrics["intervention_simulation_s"],
            "pearson_r_t5_frame_change_vs_depth_support_during_approach": correlation,
            "peak_t5_frame_change_simulation_s": float(time_s[approach][np.argmax(x)]),
            "model": meta["model"],
        }
        save_npz(
            output / f"{case}.npz", physics_tick=observation.physics_tick, simulation_time_s=time_s,
            t5_mean_abs_one_frame_change=delta, depth_corridor_support=support,
        )
    (output / "comparison.json").write_text(json.dumps({
        "schema": "chimera.safety-neural-comparison/1.0",
        "role": "offline descriptive observation",
        "populations": T5_TYPES, "approach_window_s": [4, 10],
        "study_calibration_sha256": evaluation["calibration_sha256"], "cases": results,
    }, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def main() -> None:
    """Compare the two selected study flights after their 003C exports exist."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    compare(args.study, args.output_dir)


if __name__ == "__main__":
    main()
