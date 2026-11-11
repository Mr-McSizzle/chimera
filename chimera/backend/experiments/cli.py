"""Run a real headless experiment and write a JSON report."""

from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.controllers import ControllerFactory
from chimera.backend.experiments.exceptions import ChimeraError
from chimera.backend.experiments.runner import ExperimentRunner
from chimera.backend.experiments.scenarios import list_scenarios


def main() -> int:
    """Run the requested PyBullet experiment and return its process exit status."""
    parser = argparse.ArgumentParser(description="Run a CHIMERA experiment in headless PyBullet.")
    parser.add_argument("--config", type=Path, help="Experiment configuration JSON.")
    parser.add_argument("--scenario", dest="scenario_name", choices=list_scenarios())
    parser.add_argument("--controller", dest="controller_name", choices=ControllerFactory.list_available())
    parser.add_argument("--seed", dest="random_seed", type=int)
    parser.add_argument("--output", dest="output_path", type=Path)
    parser.add_argument("--physics-hz", type=int)
    parser.add_argument("--control-hz", type=int)
    parser.add_argument("--camera-output", type=Path, help="Opt in to a 60 Hz RGB camera archive.")
    args = parser.parse_args()
    overrides = {
        key: value for key, value in vars(args).items()
        if key not in ("config", "camera_output") and value is not None
    }

    try:
        from chimera.backend.experiments.pybullet_simulation import (
            CAMERA_MOUNT_XYZ_M,
            PyBulletSimulation,
        )
        from chimera.vision.capture import CameraConfig

        config = (
            ExperimentConfig.from_json_file(args.config) if args.config else
            ExperimentConfig("hover_test", "pid", 42, Path("runs/milestone-002-hover.json"))
        )
        config = replace(config, **overrides)
        if args.camera_output and args.camera_output.resolve() == config.output_path.resolve():
            raise ValueError("Camera and telemetry outputs must use different paths")
        camera = CameraConfig() if args.camera_output else None
        simulation = PyBulletSimulation(config.physics_hz, config.control_hz, camera=camera)
        result = ExperimentRunner(config, simulation).run()
        if args.camera_output and simulation.camera_recording is not None:
            recording = simulation.camera_recording
            sequence = recording.sequence({
                "source": "cf2x_body_camera",
                "drone_model": "cf2x",
                "mount_xyz_body_m": list(CAMERA_MOUNT_XYZ_M),
                "experiment_id": result.experiment_id,
                "scenario": config.scenario_name,
                "controller": config.controller_name,
                "control_hz": config.control_hz,
                "seed": config.random_seed,
            })
            sequence.save(args.camera_output)
            print(f"Rendered {len(sequence.rgb)} frames in {recording.render_wall_s:.3f} s.")
    except ImportError as exc:
        parser.exit(2, f"Cannot load the PyBullet backend. Install requirements per README.md. {exc}\n")
    except (ChimeraError, KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"Experiment error: {exc}\n")

    status = "passed" if result.success else "failed"
    print(f"{config.scenario_name} {status}. Wrote {len(result.telemetry)} samples to {config.output_path}.")
    for error in result.errors:
        print(error)
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
