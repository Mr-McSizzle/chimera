"""Controlled disk sequences sampled at Flyvis photoreceptor locations."""

from __future__ import annotations

import numpy as np

DT_S = 0.01
FRAME_COUNT = 40
BACKGROUND = 0.5
FOREGROUND = 0.1
# The centers and radii use Flyvis's planar hex coordinates converted to x/y.
DISKS = {
    "stationary": {"center_x": (-5.0, -5.0), "radius": (2.5, 2.5)},
    "moving": {"center_x": (-5.0, 5.0), "radius": (2.5, 2.5)},
    "looming": {"center_x": (-5.0, -5.0), "radius": (2.5, 8.5)},
}


def controlled_stimuli(input_uv: np.ndarray) -> dict[str, np.ndarray]:
    """Return three float32 sequences sharing the same initial disk and contrast."""
    from flyvis.utils.hex_utils import hex_to_pixel

    x, y = hex_to_pixel(*input_uv.T)
    movies = {}
    for name, disk in DISKS.items():
        center = np.linspace(*disk["center_x"], FRAME_COUNT)[:, None]
        radius = np.linspace(*disk["radius"], FRAME_COUNT)[:, None]
        inside = (x - center) ** 2 + y**2 <= radius**2
        movies[name] = np.where(inside, FOREGROUND, BACKGROUND).astype(np.float32)
    return movies
