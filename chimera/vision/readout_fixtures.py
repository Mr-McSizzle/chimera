"""Render the fixed calibration and held-out visual trials for Milestone 004A."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pybullet as bullet

from chimera.vision.capture import CameraConfig, CameraRecorder
from chimera.vision.fixtures import PHYSICS_HZ
from chimera.vision.observation import CameraSequence

DESIGN = "chimera.looming-fixtures/1.0"
CONDITIONS = ("looming", "translation", "receding", "contrast", "brightness", "stationary")
BASELINE_FRAMES = 12
FRAME_COUNT = 48
RADIUS_M = 0.31
INITIAL_DEPTH_M = 3.0


@dataclass(frozen=True)
class TrialGroup:
    """Parameters shared by one matched set of visual conditions."""

    name: str
    split: str
    background: float
    contrast: float
    polarity: int
    center_y_m: float
    center_z_offset_m: float
    expansion_gain: float
    motion_frames: int
    translation_axis: int
    translation_sign: int


# Group membership and all parameters are fixed before inference.
GROUPS = (
    TrialGroup("c01", "calibration", .50, .10, -1, 0, 0, 1.65, 24, 1, 1),
    TrialGroup("c02", "calibration", .50, .12, 1, .22, 0, 1.55, 24, 1, -1),
    TrialGroup("c03", "calibration", .46, .11, -1, -.20, .16, 1.75, 20, 2, -1),
    TrialGroup("c04", "calibration", .54, .09, 1, .12, -.16, 1.60, 28, 2, 1),
    TrialGroup("h01", "held_out", .43, .075, -1, .30, -.20, 1.42, 30, 1, -1),
    TrialGroup("h02", "held_out", .57, .08, 1, -.34, .17, 1.86, 19, 2, 1),
    TrialGroup("h03", "held_out", .53, .15, -1, .09, .27, 1.82, 18, 1, 1),
    TrialGroup("h04", "held_out", .47, .14, 1, -.17, -.29, 1.50, 31, 2, -1),
    TrialGroup("h05", "held_out", .59, .065, -1, .44, .10, 1.94, 26, 2, -1),
    TrialGroup("h06", "held_out", .41, .07, 1, -.44, -.12, 1.38, 23, 1, 1),
    TrialGroup("h07", "held_out", .49, .135, -1, -.12, .36, 1.70, 30, 1, -1),
    TrialGroup("h08", "held_out", .52, .13, 1, .28, -.24, 1.72, 17, 2, 1),
)


def _frame_parameters(
    group: TrialGroup, condition: str, frame: int
) -> tuple[np.ndarray, float, float]:
    fraction = np.clip((frame - BASELINE_FRAMES + 1) / group.motion_frames, 0, 1)
    scale = 1 + fraction * (group.expansion_gain - 1)
    relative = np.array([INITIAL_DEPTH_M, group.center_y_m, group.center_z_offset_m])
    background = group.background
    contrast = group.polarity * group.contrast
    if condition == "looming":
        relative /= scale
    elif condition == "receding":
        relative *= scale
    elif condition == "translation":
        relative[group.translation_axis] += group.translation_sign * RADIUS_M * (scale - 1)
    elif condition == "contrast":
        contrast *= scale**2
    elif condition == "brightness":
        background += group.polarity * .11 * fraction
    return relative + [0, 0, 1], background, background + contrast


def render_trial(group: TrialGroup, condition: str) -> CameraSequence:
    """Render a matched visual-only scene through the 003B camera recorder."""
    if condition not in CONDITIONS:
        raise ValueError(f"Unknown fixture condition: {condition}")
    recorder = CameraRecorder(CameraConfig(), PHYSICS_HZ)
    client = bullet.connect(bullet.DIRECT)
    try:
        bullet.setTimeStep(1 / PHYSICS_HZ, physicsClientId=client)
        background_shape = bullet.createVisualShape(
            bullet.GEOM_BOX, halfExtents=(.05, 4, 4), physicsClientId=client,
        )
        backdrop = bullet.createMultiBody(
            baseVisualShapeIndex=background_shape, basePosition=(5, 0, 1), physicsClientId=client,
        )
        disk_shape = bullet.createVisualShape(
            bullet.GEOM_CYLINDER, radius=RADIUS_M, length=.02, physicsClientId=client,
        )
        orientation = bullet.getQuaternionFromEuler((0, np.pi / 2, 0))
        disk = bullet.createMultiBody(
            baseVisualShapeIndex=disk_shape, baseOrientation=orientation, physicsClientId=client,
        )
        for tick in range(1, FRAME_COUNT * recorder.stride + 1):
            bullet.stepSimulation(physicsClientId=client)
            if recorder.is_due(tick):
                frame = tick // recorder.stride - 1
                xyz, background, foreground = _frame_parameters(group, condition, frame)
                bullet.resetBasePositionAndOrientation(disk, xyz, orientation, physicsClientId=client)
                bullet.changeVisualShape(backdrop, -1, rgbaColor=(background,) * 3 + (1,), physicsClientId=client)
                bullet.changeVisualShape(disk, -1, rgbaColor=(foreground,) * 3 + (1,), physicsClientId=client)
                recorder.capture(client, tick, np.array([0., 0., 1.]), (0., 0., 0., 1.))
    finally:
        bullet.disconnect(physicsClientId=client)
    return recorder.sequence({
        "source": "readout_fixture",
        "design": DESIGN,
        "group": asdict(group),
        "condition": condition,
        "onset_frame_index": BASELINE_FRAMES,
        "disk_radius_m": RADIUS_M,
        "initial_depth_m": INITIAL_DEPTH_M,
    })


def main() -> None:
    """Write the predeclared fixture groups and their manifest."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for group in GROUPS:
        for condition in CONDITIONS:
            name = f"{group.name}-{condition}.npz"
            render_trial(group, condition).save(args.output_dir / name)
            files.append(name)
    manifest = {"design": DESIGN, "files": files}
    (args.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote {len(files)} rendered trials to {args.output_dir}")


if __name__ == "__main__":
    main()
