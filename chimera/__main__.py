"""Command-line entry point for Milestone 001."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from chimera.simulation import CONTROL_HZ, PHYSICS_HZ, run_mission


def main() -> None:
    parser = argparse.ArgumentParser(description="Fly CHIMERA's Milestone 001 route.")
    parser.add_argument("--gui", action="store_true", help="Show the real-time PyBullet viewer.")
    parser.add_argument(
        "--output", type=Path, default=Path("runs/milestone-001.json"), help="Telemetry JSON path."
    )
    args = parser.parse_args()

    samples = run_mission(gui=args.gui)
    telemetry = {
        "physics_hz": PHYSICS_HZ,
        "control_hz": CONTROL_HZ,
        "samples": [asdict(sample) for sample in samples],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(telemetry, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Completed mission in {samples[-1].time_s:g} simulated seconds. Wrote {args.output}.")


if __name__ == "__main__":
    main()
