"""Run pretrained Flyvis on a recorded CHIMERA camera sequence."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import resource
import sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING
from zipfile import BadZipFile
from zlib import error as DecompressionError

from chimera.backend.experiments.artifacts import attach_neural_observation, validate_camera_run
from chimera.neural.observation import SCHEMA, NeuralObservation
from chimera.vision.observation import FLYVIS_CONVERSION, CameraSequence

if TYPE_CHECKING:
    from chimera.neural.inference import FlyvisInference


def process_camera(
    camera: Path,
    output: Path,
    *,
    data_dir: Path | None = None,
    experiment: Path | None = None,
    model: FlyvisInference | None = None,
) -> NeuralObservation:
    """Process a sequence with a fresh or reused model, with an optional report link."""
    if model is not None and data_dir is not None:
        raise ValueError("Supply either a loaded Flyvis model or a weights directory")
    inputs = {camera.resolve()}
    if experiment is not None:
        inputs.add(experiment.resolve())
    if output.resolve() in inputs:
        raise ValueError("Camera, experiment report, and neural output must use different paths")
    if experiment is not None and output.exists():
        raise FileExistsError(f"Choose a new linked archive path: {output}")

    start = perf_counter()
    with camera.open("rb") as camera_file:
        camera_digest = hashlib.file_digest(camera_file, "sha256").hexdigest()
        camera_file.seek(0)
        sequence = CameraSequence.load(camera_file)
    camera_load_s = perf_counter() - start
    frame_count = len(sequence.rgb)
    if experiment is not None:
        report = json.loads(experiment.read_text(encoding="utf-8"))
        validate_camera_run(report, sequence.metadata, frame_count)

    # Model dependencies are only needed after validating the portable inputs.
    start = perf_counter()
    import torch

    from chimera.neural.inference import API_VERSION, DEFAULT_DATA_DIR, FlyvisInference

    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    reused_model = model is not None
    if model is None:
        model = FlyvisInference(DEFAULT_DATA_DIR if data_dir is None else data_dir)
    model_load_s = 0.0 if reused_model else perf_counter() - start

    start = perf_counter()
    luminance = sequence.to_flyvis_luminance(model.input_uv)
    conversion_s = perf_counter() - start
    start = perf_counter()
    activity = model.predict(luminance, dt_s=sequence.dt_s)
    inference_s = perf_counter() - start

    # ru_maxrss is in KiB on Linux and bytes on macOS.
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_rss_bytes = rss if sys.platform == "darwin" else rss * 1024
    observation = NeuralObservation(
        metadata={
            "schema": SCHEMA,
            "inference_api": API_VERSION,
            "camera_schema": sequence.metadata["schema"],
            "camera_archive_sha256": camera_digest,
            "camera": sequence.metadata,
            "frame_count": frame_count,
            "dt_s": sequence.dt_s,
            "image_conversion": FLYVIS_CONVERSION,
            "model": model.provenance,
            "inference_wall_s_including_adaptation": inference_s,
            "processing": {
                "camera_load_wall_s": camera_load_s,
                "model_load_wall_s": model_load_s,
                "model_reused": reused_model,
                "image_conversion_wall_s": conversion_s,
                "process_peak_rss_bytes_before_export": peak_rss_bytes,
                "gray_adaptation_s": 1.0,
                "platform": platform.platform(),
                "python": platform.python_version(),
                "numpy": version("numpy"),
                "torch": version("torch"),
                "device": "cpu",
                "torch_threads": torch.get_num_threads(),
                "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
            },
        },
        physics_tick=sequence.physics_tick,
        simulation_time_s=sequence.simulation_time_s,
        luminance=luminance,
        input_uv=model.input_uv,
        activity=activity,
        node_index=model.node_index,
        node_type=model.node_type,
    )
    observation.save(output, overwrite=experiment is None)
    if experiment is not None:
        try:
            attach_neural_observation(experiment, output)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"Saved {output}, but the report could not be updated: {exc}") from exc
    return observation


def main() -> None:
    """Consume a camera archive offline and save the resulting neural activity."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("camera", type=Path)
    parser.add_argument("--data-dir", type=Path, help="Directory containing the official Flyvis weights.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--experiment", type=Path, help="Attach the result to this saved experiment JSON.")
    args = parser.parse_args()

    try:
        observation = process_camera(
            args.camera, args.output, data_dir=args.data_dir, experiment=args.experiment
        )
    except (
        OSError, ValueError, KeyError, TypeError, IndexError, EOFError,
        BadZipFile, DecompressionError, ImportError, RuntimeError,
    ) as exc:
        parser.exit(2, f"Neural observation error: {exc}\n")
    metadata = observation.metadata
    print(
        f"Flyvis {observation.activity.shape} at dt={metadata['dt_s']:.8f} s in "
        f"{metadata['inference_wall_s_including_adaptation']:.3f} s. Wrote {args.output}."
    )


if __name__ == "__main__":
    main()
