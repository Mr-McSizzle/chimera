"""Render stationary, translating and expanding disk fixtures in PyBullet."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pybullet as bullet

from chimera.vision.capture import CameraConfig, CameraRecorder
from chimera.vision.observation import CameraSequence

FIXTURES = {
    "stationary": ((3.0, 0.5, 1.0), (3.0, 0.5, 1.0)),
    "moving": ((3.0, 0.5, 1.0), (3.0, -0.5, 1.0)),
    "looming": ((3.0, 0.5, 1.0), (1.05, 0.175, 1.0)),
}
PHYSICS_HZ = 240
FRAME_COUNT = 40


def render_fixture(name: str, camera: CameraConfig = CameraConfig()) -> tuple[CameraSequence, float]:
    """Render one fixed scene and return the sequence and renderer wall time."""
    first, last = FIXTURES[name]
    recorder = CameraRecorder(camera, PHYSICS_HZ)
    client = bullet.connect(bullet.DIRECT)
    try:
        bullet.setTimeStep(1 / PHYSICS_HZ, physicsClientId=client)
        backdrop = bullet.createVisualShape(
            bullet.GEOM_BOX, halfExtents=(0.05, 4.0, 4.0),
            rgbaColor=(0.55, 0.55, 0.55, 1.0), physicsClientId=client,
        )
        bullet.createMultiBody(
            baseVisualShapeIndex=backdrop, basePosition=(5.0, 0.0, 1.0), physicsClientId=client,
        )
        disk = bullet.createVisualShape(
            bullet.GEOM_CYLINDER, radius=0.27, length=0.02,
            rgbaColor=(0.12, 0.12, 0.12, 1.0), physicsClientId=client,
        )
        orientation = bullet.getQuaternionFromEuler((0, np.pi / 2, 0))
        body = bullet.createMultiBody(
            baseVisualShapeIndex=disk, basePosition=first,
            baseOrientation=orientation, physicsClientId=client,
        )
        poses = np.linspace(first, last, FRAME_COUNT)
        for tick in range(1, FRAME_COUNT * recorder.stride + 1):
            bullet.stepSimulation(physicsClientId=client)
            if recorder.is_due(tick):
                bullet.resetBasePositionAndOrientation(
                    body, poses[tick // recorder.stride - 1], orientation, physicsClientId=client
                )
                recorder.capture(client, tick, np.array([0.0, 0.0, 1.0]), (0.0, 0.0, 0.0, 1.0))
    finally:
        bullet.disconnect(physicsClientId=client)

    return recorder.sequence({
        "source": "visual_fixture",
        "fixture": name,
        "disk_first_xyz_m": list(first),
        "disk_last_xyz_m": list(last),
        "disk_radius_m": 0.27,
        "trajectory": "linear interpolation across captured frame indices",
        "randomness": "none",
    }), recorder.render_wall_s


def main() -> None:
    """Write the three canonical fixture archives."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("runs/vision/milestone-003b"))
    args = parser.parse_args()
    for name in FIXTURES:
        sequence, render_s = render_fixture(name)
        path = args.output_dir / f"{name}.npz"
        sequence.save(path)
        print(f"Rendered {len(sequence.rgb)} {name} frames in {render_s:.3f} s. Wrote {path}.")


if __name__ == "__main__":
    main()
