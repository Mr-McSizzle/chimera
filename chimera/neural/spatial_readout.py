"""Retinotopic T4/T5 readouts with calibration-only direction probes."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CELL_TYPES = ("T4a", "T4b", "T4c", "T4d", "T5a", "T5b", "T5c", "T5d")
FEATURES = ("radial_coherence", "outward_moment", "spread_growth", "image_expansion")


def retinotopic_indices(node_types: np.ndarray, node_uv: np.ndarray, input_uv: np.ndarray) -> np.ndarray:
    """Join each subtype to the actual input lattice by upstream coordinates."""
    indices = []
    for cell_type in CELL_TYPES:
        nodes = np.flatnonzero(node_types == cell_type)
        lookup = {tuple(node_uv[index]): index for index in nodes}
        if len(lookup) != len(nodes) or set(lookup) != set(map(tuple, input_uv)):
            raise ValueError(f"{cell_type} does not cover the model input lattice exactly once")
        indices.append([lookup[tuple(uv)] for uv in input_uv])
    return np.array(indices)


def probe_direction_map(response: np.ndarray, angles_deg: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fit circular resultant directions and maximum response scales per subtype."""
    radians = np.deg2rad(angles_deg)
    unit = np.column_stack((np.cos(radians), np.sin(radians)))
    tuning = response - response.min(axis=1, keepdims=True)
    resultant = tuning @ unit
    strength = np.linalg.norm(resultant, axis=1)
    if np.any(strength <= 1e-12) or np.any(response.max(axis=1) <= 0):
        raise ValueError("A subtype lacked measurable direction tuning in the probes")
    return resultant / strength[:, None], response.max(axis=1), strength / tuning.sum(axis=1)


def population_weights(activity: np.ndarray, onset: int, reference_frames: int, scale: np.ndarray) -> np.ndarray:
    """Keep only positive deviations from each subtype site's late patterned baseline."""
    baseline = activity[onset - reference_frames:onset].mean(axis=0)
    return np.maximum(activity - baseline, 0) / scale[None, :, None]


def spatial_features(weights: np.ndarray, xy: np.ndarray, directions: np.ndarray) -> tuple[np.ndarray, ...]:
    """Return radial coherence, outward moment, spread growth, mass and vector fields."""
    mass = weights.sum(axis=1)
    vectors = np.einsum("tks,kd->tsd", weights, directions)
    total = mass.sum(axis=1)
    center = (mass @ xy) / np.maximum(total[:, None], 1e-12)
    displacement = xy[None] - center[:, None]
    radius = np.linalg.norm(displacement, axis=2)
    projection = np.sum(vectors * displacement, axis=2)
    coherence = (projection / np.maximum(radius, 1e-12)).sum(axis=1) / np.maximum(total, 1e-12)
    moment = projection.mean(axis=1)
    spread = np.sqrt((mass * radius**2).sum(axis=1) / np.maximum(total, 1e-12))
    growth = spread - np.r_[np.repeat(spread[0], 3), spread[:-3]]
    return coherence, moment, growth, mass, vectors


def feature_traces(
    activity: np.ndarray, rgb: np.ndarray, xy: np.ndarray, directions: np.ndarray,
    scale: np.ndarray, onset: int, reference_frames: int,
) -> np.ndarray:
    """Compute the three neural features and the frozen 004A image-area baseline."""
    weights = population_weights(activity, onset, reference_frames, scale)
    coherence, moment, growth, _, _ = spatial_features(weights, xy, directions)
    luma = rgb @ np.array([.2126, .7152, .0722], dtype=np.float32) / np.float32(255)
    area = (np.abs(luma - np.median(luma, axis=(1, 2), keepdims=True)) > .04).mean(axis=(1, 2))
    features = np.column_stack((coherence, moment, growth, area))
    return features - features[onset - reference_frames:onset].mean(axis=0)


@dataclass(frozen=True)
class Threshold:
    """A frozen threshold and causal confirmation interval."""

    value: float
    onset: int
    hold_frames: int

    def sustained(self, trace: np.ndarray) -> np.ndarray:
        """Return the minimum feature over each complete post-baseline window."""
        return np.lib.stride_tricks.sliding_window_view(trace[self.onset:], self.hold_frames).min(axis=-1)

    def flags(self, trace: np.ndarray) -> np.ndarray:
        """Confirm on the last frame of each consecutive above-threshold window."""
        flags = np.zeros(len(trace), dtype=bool)
        flags[self.onset + self.hold_frames - 1:] = self.sustained(trace) >= self.value
        return flags


def calibrate(
    negatives: list[np.ndarray], max_false_positive_rate: float, onset: int, hold_frames: int,
) -> Threshold:
    """Set the minimum strict cutoff that permits the registered calibration false positives."""
    provisional = Threshold(0., onset, hold_frames)
    peaks = np.sort([provisional.sustained(trace).max() for trace in negatives])
    allowed = int(len(peaks) * max_false_positive_rate)
    return Threshold(float(np.nextafter(peaks[-1 - allowed], np.inf)), onset, hold_frames)


def wilson_interval(successes: int, count: int) -> list[float]:
    """Return a descriptive 95% Wilson interval across seeded groups."""
    z = 1.959963984540054
    rate = successes / count
    denominator = 1 + z**2 / count
    middle = (rate + z**2 / (2 * count)) / denominator
    half = z * np.sqrt((rate * (1 - rate) + z**2 / (4 * count)) / count) / denominator
    return [max(0., middle - half), min(1., middle + half)]
