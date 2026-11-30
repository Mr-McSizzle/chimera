"""Experiment scenario definitions."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from chimera.backend.experiments.telemetry import TelemetrySample


@dataclass(frozen=True)
class Waypoint:
    """3D position target in meters.
    
    Attributes:
        x: X coordinate in meters.
        y: Y coordinate in meters.
        z: Z coordinate (altitude) in meters.
    """
    
    x: float
    y: float
    z: float
    
    def __post_init__(self) -> None:
        """Validate that coordinates are finite."""
        if not all(math.isfinite(v) for v in (self.x, self.y, self.z)):
            raise ValueError("Waypoint coordinates must be finite")
    
    def to_array(self) -> np.ndarray:
        """Convert waypoint to NumPy array.
        
        Returns:
            Array of shape (3,) with [x, y, z].
        """
        return np.array([self.x, self.y, self.z])
    
    def to_list(self) -> list[float]:
        """Convert waypoint to list.
        
        Returns:
            List [x, y, z].
        """
        return [self.x, self.y, self.z]


@dataclass(frozen=True)
class Phase:
    """A phase of an experiment scenario.
    
    Attributes:
        name: Human-readable phase name (e.g., "takeoff", "waypoint_1").
        target: Target waypoint for this phase.
        transition_time_s: Time in seconds to transition to target.
        total_duration_s: Total phase duration in seconds.
    """
    
    name: str
    target: Waypoint
    transition_time_s: float
    total_duration_s: float
    
    def __post_init__(self) -> None:
        """Validate phase parameters."""
        if not all(math.isfinite(t) for t in (self.transition_time_s, self.total_duration_s)):
            raise ValueError("Phase times must be finite")
        if self.transition_time_s < 0:
            raise ValueError("Transition time must be non-negative")
        if self.total_duration_s < 0:
            raise ValueError("Total duration must be non-negative")
        if self.transition_time_s > self.total_duration_s:
            raise ValueError("Transition time cannot exceed total duration")


class Scenario(ABC):
    """Abstract base class for experiment scenarios."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Unique scenario identifier."""
        pass
    
    @property
    @abstractmethod
    def start_position(self) -> Waypoint:
        """Initial drone position."""
        pass
    
    @property
    @abstractmethod
    def phases(self) -> list[Phase]:
        """Ordered list of flight phases."""
        pass
    
    @abstractmethod
    def evaluate_success(self, telemetry: list[TelemetrySample]) -> dict[str, Any]:
        """Evaluate whether the experiment succeeded.
        
        Args:
            telemetry: List of telemetry samples from the experiment.
            
        Returns:
            Dictionary with 'success' (bool) and metrics (floats).
        """
        pass


class Milestone001Scenario(Scenario):
    """Original milestone scenario: hover and 4 waypoints.
    
    This scenario matches the existing milestone 001 flight plan:
    - Takeoff to 1m
    - Hover for 2 seconds
    - Visit 4 waypoints at 1m altitude
    - Land at starting position
    """
    
    # Match existing constants from simulation.py
    START_POSITION = Waypoint(0.0, 0.0, 0.0125)
    HOVER_POSITION = Waypoint(0.0, 0.0, 1.0)
    WAYPOINTS = [
        Waypoint(0.75, 0.0, 1.0),
        Waypoint(0.75, 0.75, 1.0),
        Waypoint(0.0, 0.75, 1.0),
        Waypoint(0.0, 0.0, 1.0),
    ]
    
    @property
    def name(self) -> str:
        return "milestone_001"
    
    @property
    def start_position(self) -> Waypoint:
        return self.START_POSITION
    
    @property
    def phases(self) -> list[Phase]:
        phases = [
            Phase("takeoff", self.HOVER_POSITION, 2, 4),
            Phase("hover", self.HOVER_POSITION, 1, 2),
        ]
        for i, waypoint in enumerate(self.WAYPOINTS, 1):
            phases.append(Phase(f"waypoint_{i}", waypoint, 2, 4))
        # Command below floor to ensure contact
        phases.append(Phase("land", Waypoint(0.0, 0.0, -0.08), 6, 7))
        return phases
    
    def evaluate_success(self, telemetry: list[TelemetrySample]) -> dict[str, Any]:
        """Check hover, waypoint settling, and landing against Milestone 001 limits."""
        return _evaluate_flight(self, telemetry)


class HoverTestScenario(Scenario):
    """Simple hover test for development and validation.
    
    This scenario:
    - Takes off to 1m
    - Hovers for 5 seconds
    - Lands at starting position
    """
    
    START_POSITION = Waypoint(0.0, 0.0, 0.0125)
    HOVER_POSITION = Waypoint(0.0, 0.0, 1.0)
    
    @property
    def name(self) -> str:
        return "hover_test"
    
    @property
    def start_position(self) -> Waypoint:
        return self.START_POSITION
    
    @property
    def phases(self) -> list[Phase]:
        return [
            Phase("takeoff", self.HOVER_POSITION, 2, 4),
            Phase("hover", self.HOVER_POSITION, 1, 5),
            Phase("land", Waypoint(0.0, 0.0, -0.08), 4, 5),
        ]
    
    def evaluate_success(self, telemetry: list[TelemetrySample]) -> dict[str, Any]:
        """Evaluate the full hover and the settled landing."""
        return _evaluate_flight(self, telemetry, hover_tolerance_m=0.15)


class SquarePatternScenario(Scenario):
    """Fly a square pattern at constant altitude.
    
    Demonstrates extensibility with a custom flight pattern.
    """
    
    START_POSITION = Waypoint(0.0, 0.0, 0.0125)
    ALTITUDE = 1.5
    SIDE_LENGTH = 1.0
    
    @property
    def name(self) -> str:
        return "square_pattern"
    
    @property
    def start_position(self) -> Waypoint:
        return self.START_POSITION
    
    @property
    def phases(self) -> list[Phase]:
        # Define square corners
        corners = [
            Waypoint(self.SIDE_LENGTH, 0.0, self.ALTITUDE),
            Waypoint(self.SIDE_LENGTH, self.SIDE_LENGTH, self.ALTITUDE),
            Waypoint(0.0, self.SIDE_LENGTH, self.ALTITUDE),
            Waypoint(0.0, 0.0, self.ALTITUDE),
        ]
        
        phases = [
            Phase("takeoff", Waypoint(0.0, 0.0, self.ALTITUDE), 3, 5),
        ]
        for i, corner in enumerate(corners, 1):
            phases.append(Phase(f"corner_{i}", corner, 2, 4))
        phases.append(Phase("land", Waypoint(0.0, 0.0, -0.08), 5, 6))
        return phases
    
    def evaluate_success(self, telemetry: list[TelemetrySample]) -> dict[str, Any]:
        """Count corners actually reached and verify a settled landing."""
        metrics = _evaluate_flight(self, telemetry)
        metrics["corners_reached"] = sum(
            name.startswith("corner_") for name in metrics["settled_phases"]
        )
        return metrics


def _evaluate_flight(
    scenario: Scenario,
    telemetry: list[TelemetrySample],
    *,
    hover_tolerance_m: float = 0.10,
) -> dict[str, Any]:
    """Evaluate the built-in flights using state, timing, and contact telemetry."""
    phases = scenario.phases
    samples_by_phase: dict[str, list[TelemetrySample]] = {}
    for sample in telemetry:
        samples_by_phase.setdefault(sample.phase, []).append(sample)

    errors = []
    if list(samples_by_phase) != ["start", *(phase.name for phase in phases)]:
        errors.append("Telemetry does not contain all expected phases in order")

    settled_phases = []
    max_hover_error = None
    phase_end_s = 0.0
    for phase in phases:
        phase_end_s += phase.total_duration_s
        samples = samples_by_phase.get(phase.name, [])
        if not samples or not math.isclose(
            samples[-1].time_s, phase_end_s, rel_tol=0, abs_tol=1e-9
        ):
            errors.append(f"Incomplete phase: {phase.name}")
            continue

        # Use a time window so the acceptance criteria do not depend on control rate.
        settled = [sample for sample in samples if sample.time_s > phase_end_s - 0.5 + 1e-9]
        if phase.name == "hover":
            settled = samples
        speed = max(math.hypot(*sample.velocity_xyz_m_s) for sample in settled)
        goal = phase.target.to_list()
        if phase.name == "land":
            pad_error = max(math.dist(sample.position_xyz_m[:2], goal[:2]) for sample in settled)
            valid = (
                all(sample.ground_contact for sample in settled)
                and pad_error <= 0.10 and speed <= 0.05
            )
        else:
            error = max(math.dist(sample.position_xyz_m, goal) for sample in settled)
            tolerance = hover_tolerance_m if phase.name == "hover" else 0.10
            if phase.name == "hover":
                max_hover_error = error
            valid = (
                error <= tolerance and speed <= 0.15
                and not any(sample.ground_contact for sample in settled)
            )

        if valid:
            settled_phases.append(phase.name)
        else:
            errors.append(f"Drone did not settle within position, speed, and contact limits in {phase.name}")

    metrics = {
        "success": not errors,
        "errors": errors,
        "settled_phases": settled_phases,
        "phases_completed": len(samples_by_phase),
        "total_duration_s": telemetry[-1].time_s if telemetry else 0.0,
        "max_position_error_m": max(
            (math.dist(sample.position_xyz_m, sample.target_xyz_m) for sample in telemetry),
            default=0.0,
        ),
        "max_velocity_m_s": max(
            (math.hypot(*sample.velocity_xyz_m_s) for sample in telemetry), default=0.0,
        ),
    }
    if max_hover_error is not None:
        metrics["max_hover_error_m"] = max_hover_error
    return metrics


class ObstacleSafetyScenario(Scenario):
    """Straight approach, hold and landing for the bounded obstacle study."""

    name = "obstacle_safety"
    start_position = Waypoint(0.0, 0.0, 0.0125)

    @property
    def phases(self) -> list[Phase]:
        goal = Waypoint(2.75, 0.0, 0.8)
        return [
            Phase("takeoff", Waypoint(0.0, 0.0, 0.8), 2, 4),
            Phase("approach", goal, 5.5, 6),
            Phase("obstacle_hold", goal, 0, 1.5),
            Phase("land", Waypoint(goal.x, goal.y, -0.08), 4, 5),
        ]

    def evaluate_success(self, telemetry: list[TelemetrySample]) -> dict[str, Any]:
        """Require a settled landing independently of the intervention location."""
        final = telemetry[-1]
        landed = final.ground_contact and math.hypot(*final.velocity_xyz_m_s) <= .05
        return {
            "success": landed,
            "errors": [] if landed else ["Drone did not settle on the ground"],
            "total_duration_s": final.time_s,
        }


# Scenario registry for lookup by name
SCENARIO_REGISTRY: dict[str, type[Scenario]] = {
    "milestone_001": Milestone001Scenario,
    "hover_test": HoverTestScenario,
    "square_pattern": SquarePatternScenario,
    "obstacle_safety": ObstacleSafetyScenario,
}


def create_scenario(name: str) -> Scenario:
    """Create a scenario instance by name.
    
    Args:
        name: Scenario name (e.g., "milestone_001").
        
    Returns:
        Scenario instance.
        
    Raises:
        ConfigurationError: If scenario name is unknown.
    """
    from chimera.backend.experiments.exceptions import ConfigurationError
    
    if name not in SCENARIO_REGISTRY:
        available = list(SCENARIO_REGISTRY.keys())
        raise ConfigurationError(
            f"Unknown scenario '{name}'. Available: {available}"
        )
    return SCENARIO_REGISTRY[name]()


def list_scenarios() -> list[str]:
    """List all available scenario names.
    
    Returns:
        List of scenario names.
    """
    return list(SCENARIO_REGISTRY.keys())
