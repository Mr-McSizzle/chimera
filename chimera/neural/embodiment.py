"""Versioned non-actuating contracts for recorded embodiment observations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

SCHEMA = "chimera.embodiment-probe/1.0"


class SensoryModel(Protocol):
    """Minimal sensory model contract, independent of an artificial body."""

    provenance: dict
    node_type: np.ndarray

    def predict(self, luminance: np.ndarray, *, dt_s: float) -> np.ndarray: ...


@dataclass(frozen=True)
class NeuralSignals:
    """Named interpreted values on the sensory input clock."""

    source_id: str
    model_id: str
    time_s: np.ndarray
    names: tuple[str, ...]
    values: np.ndarray

    def __post_init__(self) -> None:
        validate_series(self.time_s, self.values, self.names)


@dataclass(frozen=True)
class RecordedBody:
    """Measured body state on its own clock, with explicit feature units."""

    source_id: str
    time_s: np.ndarray
    names: tuple[str, ...]
    units: tuple[str, ...]
    values: np.ndarray

    def __post_init__(self) -> None:
        validate_series(self.time_s, self.values, self.names)
        if len(self.units) != len(self.names):
            raise ValueError("Body feature units must match names")


def validate_series(times: np.ndarray, values: np.ndarray, names: tuple[str, ...]) -> None:
    """Reject ambiguous clocks, duplicate names and non-finite series."""
    if (
        times.ndim != 1 or not len(times) or not np.isfinite(times).all()
        or times[0] < 0 or np.any(np.diff(times) <= 0)
        or values.shape != (len(times), len(names)) or not names or len(set(names)) != len(names)
        or not np.isfinite(values).all()
    ):
        raise ValueError("Invalid observation clock, signal names or values")


def probe_recording(
    body: RecordedBody, intact: NeuralSignals, perturbed: NeuralSignals, *, max_age_s: float,
) -> dict:
    """Join each neural frame to the latest measured body sample at or before it.

    Sample age is retained. This contract exposes recorded observations and
    comparisons only. It has no command, actuator, or policy interface.
    """
    if (
        intact.source_id != perturbed.source_id or intact.model_id != perturbed.model_id
        or intact.names != perturbed.names or not np.array_equal(intact.time_s, perturbed.time_s)
        or not np.isfinite(max_age_s) or max_age_s < 0
    ):
        raise ValueError("Paired neural signals must share source, model and clock")
    indices = np.searchsorted(body.time_s, intact.time_s, side="right") - 1
    if np.any(indices < 0) or intact.time_s[-1] > body.time_s[-1] + 1e-12:
        raise ValueError("Body recording does not cover neural timestamps")
    ages = intact.time_s - body.time_s[indices]
    if np.any(ages > max_age_s + 1e-12):
        raise ValueError("Body observation gap exceeds allowed sample age")
    return {
        "schema": SCHEMA, "role": "recorded non-actuating comparison",
        "body_source_id": body.source_id, "neural_source_id": intact.source_id,
        "model_id": intact.model_id, "simulation_time_s": intact.time_s.tolist(),
        "body_sample_time_s": body.time_s[indices].tolist(), "body_sample_age_s": ages.tolist(),
        "body_feature_names": list(body.names), "body_feature_units": list(body.units),
        "body_values": body.values[indices].tolist(), "signal_names": list(intact.names),
        "intact_signals": intact.values.tolist(), "perturbed_signals": perturbed.values.tolist(),
        "signal_difference": (perturbed.values - intact.values).tolist(),
    }
