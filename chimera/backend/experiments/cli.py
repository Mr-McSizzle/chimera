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
    parser.add_argument("--safety-case", help="Scene for the obstacle_safety scenario.")
    parser.add_argument("--unshielded", action="store_true", help="Disable the geometry oracle for a failure control.")
    parser.add_argument("--depth-output", type=Path, help="Export ideal renderer depth for the obstacle study.")
    args = parser.parse_args()
    overrides = {
        key: value for key, value in vars(args).items()
        if key not in ("config", "camera_output", "safety_case", "unshielded", "depth_output")
        and value is not None
    }

    try:
        from chimera.backend.experiments.pybullet_simulation import PyBulletSimulation
        from chimera.backend.experiments.safety import SafetyTrial
        from chimera.vision.capture import CameraConfig

        config = (
            ExperimentConfig.from_json_file(args.config) if args.config else
            ExperimentConfig("hover_test", "pid", 42, Path("runs/milestone-002-hover.json"))
        )
        config = replace(config, **overrides)
        paths = [path.resolve() for path in (config.output_path, args.camera_output, args.depth_output) if path]
        if len(paths) != len(set(paths)):
            raise ValueError("RGB, depth and telemetry outputs must use different paths")
        if args.depth_output and not (args.camera_output and args.safety_case):
            raise ValueError("Depth export requires --camera-output and --safety-case")
        if args.unshielded and not args.safety_case:
            raise ValueError("--unshielded requires a safety case")
        safety = SafetyTrial(args.safety_case, oracle_enabled=not args.unshielded) if args.safety_case else None
        camera = CameraConfig() if args.camera_output else None
        simulation = PyBulletSimulation(config.physics_hz, config.control_hz, camera=camera, safety=safety)
        result = ExperimentRunner(config, simulation).run()
        if args.camera_output and simulation.camera_recording is not None:
            recording = simulation.camera_recording
            simulation.save_camera(result, args.camera_output, depth_path=args.depth_output)
            print(f"Camera rendering took {recording.render_wall_s:.3f} s.")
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
