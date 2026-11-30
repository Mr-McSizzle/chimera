"""Configuration management for experiments."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chimera.backend.experiments.exceptions import ConfigurationError


def validate_rates(physics_hz: int, control_hz: int) -> None:
    """Require positive integer rates with whole physics steps per control tick."""
    if any(type(rate) is not int or rate <= 0 for rate in (physics_hz, control_hz)):
        raise ConfigurationError("Physics and control rates must be positive integers")
    if physics_hz % control_hz:
        raise ConfigurationError("Physics rate must be a multiple of control rate")


@dataclass(frozen=True)
class ExperimentConfig:
    """Configuration for a single experiment run.
    
    Attributes:
        scenario_name: Name of the scenario to run (e.g., "milestone_001").
        controller_name: Name of the controller to use (e.g., "pid").
        random_seed: Random seed for deterministic execution.
        output_path: Path where results JSON will be saved.
        metadata: Additional metadata to include in results.
    """
    
    scenario_name: str
    controller_name: str
    random_seed: int
    output_path: Path
    metadata: dict[str, Any] = field(default_factory=dict)
    physics_hz: int = 240
    control_hz: int = 48

    def __post_init__(self) -> None:
        """Validate rates and the Gymnasium seed before allocating physics resources."""
        validate_rates(self.physics_hz, self.control_hz)
        if type(self.random_seed) is not int or self.random_seed < 0:
            raise ConfigurationError("Random seed must be a non-negative integer")
    
    def to_dict(self) -> dict[str, Any]:
        """Convert configuration to dictionary.
        
        Returns:
            Dictionary representation suitable for JSON serialization.
        """
        return {
            "scenario_name": self.scenario_name,
            "controller_name": self.controller_name,
            "random_seed": self.random_seed,
            "output_path": str(self.output_path),
            "metadata": self.metadata,
            "physics_hz": self.physics_hz,
            "control_hz": self.control_hz,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExperimentConfig:
        """Create configuration from dictionary.
        
        Args:
            data: Dictionary with configuration fields.
            
        Returns:
            ExperimentConfig instance.
        """
        return cls(
            scenario_name=data["scenario_name"],
            controller_name=data["controller_name"],
            random_seed=data["random_seed"],
            output_path=Path(data["output_path"]),
            metadata=data.get("metadata", {}),
            physics_hz=data.get("physics_hz", 240),
            control_hz=data.get("control_hz", 48),
        )
    
    @classmethod
    def from_json_file(cls, path: Path) -> ExperimentConfig:
        """Load configuration from JSON file.
        
        Args:
            path: Path to JSON configuration file.
            
        Returns:
            ExperimentConfig instance.
        """
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)
    
    def save_json(self, path: Path) -> None:
        """Save configuration to JSON file.
        
        Args:
            path: Path where JSON will be written.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2)
