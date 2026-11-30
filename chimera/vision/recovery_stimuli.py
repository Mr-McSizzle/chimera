"""Controlled synthetic image-plane inputs for the spatial readout study."""

from __future__ import annotations

import numpy as np

from chimera.vision.observation import COORDINATES, SCHEMA, CameraSequence


def _grid(size: int) -> tuple[np.ndarray, np.ndarray]:
    axis = np.arange(size, dtype=np.float64) - (size - 1) / 2
    return np.meshgrid(axis, -axis)


def _sequence(frames: np.ndarray, source: dict, fps: int) -> CameraSequence:
    # Reuse the archive clock and image preprocessing, with explicit synthetic provenance.
    rgb = np.repeat(np.rint(np.clip(frames, 0, 1) * 255).astype(np.uint8)[..., None], 3, axis=3)
    count, height, width, _ = rgb.shape
    ticks = np.arange(1, count + 1, dtype=np.int64) * 4
    return CameraSequence(
        {
            "schema": SCHEMA, "pixel_format": "RGB8", "projection": "perspective",
            "coordinates": COORDINATES, "width": width, "height": height,
            "vertical_fov_deg": 60., "near_m": .02, "far_m": 20.,
            "physics_hz": 4 * fps, "camera_hz": fps, "renderer": "synthetic_image_plane",
            "provenance": {"source": "synthetic_visual_stimulus", **source},
        },
        rgb, ticks, ticks / (4 * fps),
        np.zeros((count, 3)), np.tile([0., 0., 0., 1.], (count, 1)),
    )


def visual_trial(protocol: dict, seed: int, group_index: int, condition: str) -> CameraSequence:
    """Produce one matched disk condition from the frozen seed and protocol."""
    if condition not in protocol["conditions"]:
        raise ValueError(f"Unknown visual condition: {condition}")
    rng = np.random.default_rng(seed)
    x, y = _grid(protocol["raster_size"])
    center_x, center_y = rng.uniform(-15, 15, size=2)
    radius = rng.uniform(8, 11)
    gain = rng.uniform(1.55, 1.98)
    background = rng.uniform(.43, .57)
    contrast = rng.uniform(.058, .096) * (1 if group_index % 4 < 2 else -1)
    amplitude = rng.uniform(.025, .055)
    phases = rng.uniform(0, 2 * np.pi, size=2)
    motion_angle = rng.uniform(0, 2 * np.pi)
    motion_frames = int(rng.integers(21, 27) if group_index % 2 == 0 else rng.integers(30, 37))
    onset = protocol["onset_frame_index"]
    movie = []
    for frame in range(protocol["frames"]):
        progress = np.clip((frame - onset + 1) / motion_frames, 0, 1)
        scale = 1 + progress * (gain - 1)
        offset = radius * (scale - 1) if condition == "translation" else 0
        shift = 10 * progress if condition == "background_motion" else 0
        texture = .5 * (
            np.sin((x - shift) * .19 + phases[0]) + np.cos((x - shift) * .07 + y * .23 + phases[1])
        )
        width = radius * scale if condition == "looming" else radius
        if condition == "receding":
            width /= scale
        disk = (
            (x - center_x - offset * np.cos(motion_angle)) ** 2
            + (y - center_y - offset * np.sin(motion_angle)) ** 2 <= width**2
        )
        disk_contrast = contrast * scale**2 if condition == "contrast" else contrast
        ramp = np.sign(contrast) * .11 * progress if condition == "brightness" else 0
        movie.append(background + amplitude * texture + ramp + disk_contrast * disk)
    return _sequence(np.array(movie), {
        "protocol": protocol["protocol"], "seed": seed, "condition": condition,
        "center_xy_pixels": [center_x, center_y], "initial_radius_pixels": radius,
        "radius_gain": gain, "signed_contrast": contrast, "background": background,
        "texture_amplitude": amplitude, "motion_frames": motion_frames,
        "onset_frame_index": onset,
    }, protocol["fps"])


def direction_probe(protocol: dict, angle_deg: int, contrast: float) -> CameraSequence:
    """Sweep a bright or dark edge across the lattice in a known raster direction."""
    size = protocol["raster_size"]
    x, y = _grid(size)
    angle = np.deg2rad(angle_deg)
    along = x * np.cos(angle) + y * np.sin(angle)
    onset = protocol["onset_frame_index"]
    travel = np.linspace(-size * .75, size * .75, protocol["frames"] - onset)
    offset = np.r_[np.full(onset, travel[0]), travel]
    movie = .5 + contrast * (along[None] <= offset[:, None, None])
    return _sequence(movie, {
        "protocol": protocol["protocol"], "probe_angle_deg": angle_deg, "signed_contrast": contrast,
    }, protocol["fps"])
