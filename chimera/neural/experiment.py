"""Run and record the three Milestone 003A Flyvis stimuli."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from chimera.neural.inference import API_VERSION, DEFAULT_DATA_DIR, FlyvisInference
from chimera.neural.stimuli import BACKGROUND, DISKS, DT_S, FOREGROUND, controlled_stimuli


def run_experiment(data_dir: Path, output_dir: Path) -> dict:
    """Save raw inputs and responses in NPZ and write a JSON provenance report."""
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    start = perf_counter()
    model = FlyvisInference(data_dir)
    load_s = perf_counter() - start

    movies = controlled_stimuli(model.input_uv)
    arrays = {
        "sample_time_s": DT_S * np.arange(1, len(movies["stationary"]) + 1),
        "input_uv": model.input_uv,
        "node_index": model.node_index,
        "node_type": model.node_type,
        "node_uv": model.node_uv,
        "node_role": model.node_role,
    }
    stimuli = {}
    for name, movie in movies.items():
        start = perf_counter()
        activity = model.predict(movie, dt_s=DT_S)
        runtime_s = perf_counter() - start
        arrays[f"{name}_luminance"] = movie
        arrays[f"{name}_activity"] = activity
        stimuli[name] = {
            "disk": DISKS[name],
            "api_input_shape": list(movie.shape),
            "flyvis_input_shape": [1, len(movie), 1, movie.shape[1]],
            "output_shape": list(activity.shape),
            "output_dtype": str(activity.dtype),
            "inference_wall_s_including_adaptation": runtime_s,
            "activity_min": float(activity.min()),
            "activity_max": float(activity.max()),
        }

    differences = {}
    for first, second in combinations(movies, 2):
        delta = np.subtract(arrays[f"{first}_activity"], arrays[f"{second}_activity"], dtype=np.float64)
        differences[f"{first}_vs_{second}"] = float(np.sqrt(np.mean(delta**2)))

    output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = output_dir / "responses.npz"
    np.savez_compressed(raw_path, **arrays)
    report = {
        "api_version": API_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "model": model.provenance,
        "environment": {
            "device": "cpu",
            "torch_threads": torch.get_num_threads(),
            "torch_deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {
                name: version(name)
                for name in ("flyvis", "torch", "torchvision", "numpy", "scipy", "datamate")
            },
        },
        "timing": {"model_load_wall_s": load_s, "dt_s": DT_S, "gray_adaptation_s": 1.0},
        "luminance": {"background": BACKGROUND, "foreground": FOREGROUND},
        "stimuli": stimuli,
        "pairwise_activity_rmse": differences,
        "raw_data": {
            "file": raw_path.name,
            "sha256": hashlib.sha256(raw_path.read_bytes()).hexdigest(),
        },
    }
    (output_dir / "report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    """Run the benchmark with an explicit weights directory and output path."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output-dir", type=Path, default=Path("runs/neural/milestone-003a"))
    args = parser.parse_args()
    report = run_experiment(args.data_dir, args.output_dir)
    print(f"Wrote {len(report['stimuli'])} real Flyvis responses to {args.output_dir}")


if __name__ == "__main__":
    main()
