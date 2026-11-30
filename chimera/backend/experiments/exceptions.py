"""Custom exceptions for CHIMERA experiment framework."""

from __future__ import annotations


class ChimeraError(Exception):
    """Base exception for CHIMERA."""


class ConfigurationError(ChimeraError):
    """Invalid configuration."""


class SimulationError(ChimeraError):
    """Simulation failed or diverged."""


class ControllerError(ChimeraError):
    """Controller computation failed."""


class ScenarioError(ChimeraError):
    """Scenario definition or execution error."""
