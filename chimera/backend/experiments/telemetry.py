"""Telemetry recording and result management."""

from __future__ import annotations

import json
import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from chimera.backend.experiments.config import ExperimentConfig


@dataclass(frozen=True)
class TelemetrySample:
    """Single timestep observation during experiment.
    
    This format matches the existing telemetry structure from simulation.py
    for backward compatibility.
    
    Attributes:
        time_s: Simulated time in seconds.
        phase: Current phase name (e.g., "takeoff", "waypoint_1").
        target_xyz_m: Target position [x, y, z] in meters.
        position_xyz_m: Actual position [x, y, z] in meters.
        attitude_rpy_rad: Roll, pitch, yaw in radians.
        velocity_xyz_m_s: Velocity [x, y, z] in m/s.
        ground_contact: Whether drone is touching the ground.
    """
    
    time_s: float
    phase: str
    target_xyz_m: list[float]
    position_xyz_m: list[float]
    attitude_rpy_rad: list[float]
    velocity_xyz_m_s: list[float]
    ground_contact: bool
    
    def __post_init__(self) -> None:
        """Validate telemetry sample."""
        # Check for non-finite values
        all_values = (
            [self.time_s]
            + self.target_xyz_m
            + self.position_xyz_m
            + self.attitude_rpy_rad
            + self.velocity_xyz_m_s
        )
        if not all(math.isfinite(v) for v in all_values):
            raise ValueError(f"Non-finite values in telemetry at t={self.time_s}")
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization.
        
        Returns:
            Dictionary representation.
        """
        return {
            "time_s": self.time_s,
            "phase": self.phase,
            "target_xyz_m": self.target_xyz_m,
            "position_xyz_m": self.position_xyz_m,
            "attitude_rpy_rad": self.attitude_rpy_rad,
            "velocity_xyz_m_s": self.velocity_xyz_m_s,
            "ground_contact": bool(self.ground_contact),
        }


@dataclass
class ExperimentResult:
    """Complete experiment output with telemetry and metadata.
    
    Attributes:
        experiment_id: Unique identifier for this run.
        timestamp: ISO-8601 timestamp when experiment started.
        config: Experiment configuration.
        telemetry: List of telemetry samples.
        success: Whether experiment succeeded.
        metrics: Success metrics and statistics.
        errors: List of error messages (empty if successful).
        software_versions: Software version information.
        hardware_info: Hardware platform information.
    """
    
    experiment_id: str
    timestamp: str
    config: ExperimentConfig
    telemetry: list[TelemetrySample]
    success: bool
    metrics: dict[str, Any]
    errors: list[str] = field(default_factory=list)
    software_versions: dict[str, str] = field(default_factory=dict)
    hardware_info: dict[str, str] = field(default_factory=dict)
    simulation_info: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization.
        
        Returns:
            Dictionary representation.
        """
        return {
            "experiment_id": self.experiment_id,
            "timestamp": self.timestamp,
            "config": self.config.to_dict(),
            "telemetry": [s.to_dict() for s in self.telemetry],
            "success": self.success,
            "metrics": self.metrics,
            "errors": self.errors,
            "software_versions": self.software_versions,
            "hardware_info": self.hardware_info,
            "simulation_info": self.simulation_info,
        }
    
    def save_json(self, path: Path | None = None) -> None:
        """Save result to JSON file.
        
        Args:
            path: Output path. If None, uses config.output_path.
        """
        output_path = path if path is not None else self.config.output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, allow_nan=False, indent=2)


class TelemetryRecorder:
    """Records telemetry during experiment execution.
    
    This class collects samples, validates them, and provides
    access to the recorded data.
    """
    
    def __init__(self) -> None:
        """Initialize empty recorder."""
        self._samples: list[TelemetrySample] = []
        self._sample_count = 0
    
    def record(self, sample: TelemetrySample) -> None:
        """Record a telemetry sample.
        
        Args:
            sample: Telemetry sample to record.
            
        Raises:
            ValueError: If sample contains non-finite values.
        """
        # Validation happens in TelemetrySample.__post_init__
        self._samples.append(sample)
        self._sample_count += 1
    
    def get_samples(self) -> list[TelemetrySample]:
        """Get all recorded samples.
        
        Returns:
            List of telemetry samples in recording order.
        """
        return self._samples.copy()
    
    def get_sample_count(self) -> int:
        """Get number of recorded samples.
        
        Returns:
            Number of samples.
        """
        return self._sample_count
    
    def compute_statistics(self) -> dict[str, Any]:
        """Compute statistics over recorded telemetry.
        
        Returns:
            Dictionary with statistical metrics.
        """
        if not self._samples:
            return {}
        
        # Compute max position error and velocity
        max_position_error = 0.0
        max_velocity = 0.0
        
        for sample in self._samples:
            error = math.dist(sample.position_xyz_m, sample.target_xyz_m)
            max_position_error = max(max_position_error, error)
            
            velocity = math.hypot(*sample.velocity_xyz_m_s)
            max_velocity = max(max_velocity, velocity)
        
        return {
            "sample_count": self._sample_count,
            "total_duration_s": self._samples[-1].time_s if self._samples else 0.0,
            "max_position_error_m": max_position_error,
            "max_velocity_m_s": max_velocity,
        }


def create_experiment_id() -> str:
    """Generate a unique experiment identifier.
    
    Returns:
        Experiment ID in format: exp-YYYYMMDD-HHMMSS-<short-uuid>
    """
    now = datetime.now(timezone.utc)
    date_part = now.strftime("%Y%m%d-%H%M%S")
    uuid_part = str(uuid.uuid4())[:8]
    return f"exp-{date_part}-{uuid_part}"


def get_timestamp() -> str:
    """Get current timestamp in ISO-8601 format.
    
    Returns:
        ISO-8601 timestamp string.
    """
    return datetime.now(timezone.utc).isoformat()
