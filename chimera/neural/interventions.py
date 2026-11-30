"""Portable versioned intervention settings and evidence contracts."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

SCHEMA = "chimera.neural-intervention/1.0"
IMPLEMENTATION = "chimera.flyvis-state-clamp/1.0"


@dataclass(frozen=True)
class Intervention:
    """Clamp selected activity after updates whose timestamps lie in [start, end).

    Gray adaptation is always intact. A sham traverses the same state hook
    and clones the activity tensor without assigning the clamp value.
    """

    cell_types: tuple[str, ...]
    start_s: float
    end_s: float
    mode: str = "clamp"
    value: float = 0.0
    schema: str = SCHEMA

    def __post_init__(self) -> None:
        if self.schema != SCHEMA or self.mode not in ("intact", "sham", "clamp"):
            raise ValueError("Unsupported intervention schema or mode")
        if (
            not isinstance(self.cell_types, tuple) or not self.cell_types
            or any(not isinstance(name, str) or not name for name in self.cell_types)
            or len(set(self.cell_types)) != len(self.cell_types)
        ):
            raise ValueError("Select unique nonempty cell type labels")
        for value in (self.start_s, self.end_s, self.value):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Intervention settings must be finite numbers")
        if not 0 <= self.start_s < self.end_s:
            raise ValueError("Intervention requires 0 <= start_s < end_s")

    def to_dict(self) -> dict:
        result = asdict(self)
        result["cell_types"] = list(self.cell_types)
        return result

    @classmethod
    def from_dict(cls, value: dict) -> Intervention:
        """Validate a serialized configuration."""
        return cls(**{**value, "cell_types": tuple(value["cell_types"])})

    def active_frames(self, times: np.ndarray) -> np.ndarray:
        """Resolve the recorded clock without resampling or rounding window edges."""
        times = np.asarray(times)
        if times.ndim != 1 or not len(times) or not np.isfinite(times).all():
            raise ValueError("Expected finite input timestamps")
        if times[0] < 0 or np.any(np.diff(times) <= 0):
            raise ValueError("Input timestamps must increase")
        active = (times >= self.start_s) & (times < self.end_s)
        if not active.any():
            raise ValueError("Intervention window selects no recorded frames")
        return active


@dataclass(frozen=True)
class InterventionResult:
    """Activity plus internal hook evidence, with no motor-control outputs."""

    activity: np.ndarray
    active: np.ndarray
    pre_clamp_mean: np.ndarray
    post_clamp_mean: np.ndarray
    audit: dict
