"""Experiment runner orchestration."""

from __future__ import annotations

import hashlib
import json
import math
import platform
import subprocess
import sys
from dataclasses import replace
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path

import numpy as np

from chimera.backend.experiments.config import ExperimentConfig
from chimera.backend.experiments.controllers import ControllerFactory
from chimera.backend.experiments.exceptions import ConfigurationError, SimulationError
from chimera.backend.experiments.scenarios import ObstacleSafetyScenario, create_scenario
from chimera.backend.experiments.simulation_interface import SimulationInterface
from chimera.backend.experiments.telemetry import (
    ExperimentResult,
    TelemetryRecorder,
    TelemetrySample,
    create_experiment_id,
    get_timestamp,
)


class ExperimentRunner:
    """Orchestrates experiment execution from start to finish.
    
    This class coordinates the scenario, controller, simulation, and
    telemetry recording to execute a complete experiment.
    """
    
    # Default rates matching existing milestone implementation
    PHYSICS_HZ = 240
    CONTROL_HZ = 48
    
    def __init__(
        self,
        config: ExperimentConfig,
        sim_interface: SimulationInterface,
        physics_hz: int | None = None,
        control_hz: int | None = None,
    ) -> None:
        """Initialize experiment runner.
        
        Args:
            config: Experiment configuration.
            sim_interface: Simulation backend interface.
            physics_hz: Physics update frequency.
            control_hz: Control update frequency.
        """
        self.config = replace(
            config,
            physics_hz=config.physics_hz if physics_hz is None else physics_hz,
            control_hz=config.control_hz if control_hz is None else control_hz,
        )
        self.sim = sim_interface
        self.physics_hz = self.config.physics_hz
        self.control_hz = self.config.control_hz
        self.control_dt = 1.0 / self.control_hz
        simulation_info = self.sim.get_metadata()
        for rate in ("physics_hz", "control_hz"):
            if rate in simulation_info and simulation_info[rate] != getattr(self.config, rate):
                raise ConfigurationError(f"Runner and simulation disagree on {rate}")
        
        # Load scenario and controller
        self.scenario = create_scenario(config.scenario_name)
        self.safety = getattr(self.sim, "safety", None)
        if (self.safety is not None) != isinstance(self.scenario, ObstacleSafetyScenario):
            raise ConfigurationError("The obstacle safety scenario and safety scene must be used together")
        self.controller = ControllerFactory.create(config.controller_name)
        
        # Telemetry recorder
        self.recorder = TelemetryRecorder()
    
    def run(self) -> ExperimentResult:
        """Execute the experiment.
        
        Returns:
            Complete experiment result with telemetry and metrics.
        """
        experiment_id = create_experiment_id()
        timestamp = get_timestamp()
        self.recorder = TelemetryRecorder()
        
        try:
            self.controller.reset()
            # Initialize simulation
            start_pos = self.scenario.start_position.to_array()
            observation = self.sim.reset(start_pos, self.config.random_seed)
            
            # Record initial state
            initial_sample = self._create_sample(
                tick=0,
                phase="start",
                target=start_pos,
                observation=observation,
            )
            self.recorder.record(initial_sample)
            
            # Execute all phases
            previous_goal = start_pos
            tick = 1
            motors_off = False
            
            for phase in self.scenario.phases:
                goal_xyz = phase.target.to_array()
                duration_ticks = phase.total_duration_s * self.control_hz
                phase_steps = round(duration_ticks)
                if not math.isclose(duration_ticks, phase_steps, rel_tol=0, abs_tol=1e-9):
                    raise ConfigurationError(f"Phase {phase.name} must span whole control ticks")
                transition_ticks = phase.transition_time_s * self.control_hz
                
                for phase_tick in range(1, phase_steps + 1):
                    # Compute interpolated target
                    fraction = min(phase_tick / transition_ticks, 1.0) if transition_ticks else 1.0
                    target = previous_goal + fraction * (goal_xyz - previous_goal)
                    if self.safety is not None:
                        target = self.safety.target(phase.name, observation, target, (tick - 1) / self.control_hz)
                    
                    # Compute control
                    if motors_off:
                        rpm = np.zeros(4)
                    else:
                        rpm = self.controller.compute_control(observation, target, self.control_dt)
                    
                    if not np.isfinite(rpm).all():
                        raise SimulationError(
                            f"Non-finite motor command during {phase.name}"
                        )
                    
                    # Step simulation
                    observation, terminated, truncated = self.sim.step(rpm)
                    
                    if terminated or truncated:
                        raise SimulationError(
                            f"Simulation ended prematurely during {phase.name}"
                        )
                    
                    # Record telemetry
                    sample = self._create_sample(
                        tick=tick,
                        phase=phase.name,
                        target=target,
                        observation=observation,
                    )
                    self.recorder.record(sample)
                    if phase.name == "land" and sample.ground_contact:
                        motors_off = True
                    tick += 1
                
                previous_goal = goal_xyz
            
            # Evaluate success
            telemetry = self.recorder.get_samples()
            metrics = self.scenario.evaluate_success(telemetry)
            if self.safety is not None:
                obstacle_metrics = self.safety.evaluate(telemetry)
                metrics["obstacle_safety"] = obstacle_metrics
                metrics["errors"].extend(obstacle_metrics["errors"])
                metrics["success"] = metrics["success"] and obstacle_metrics["success"]
            success = metrics.get("success", False)
            errors = metrics.get("errors", [])
            
            # Create result
            result = ExperimentResult(
                experiment_id=experiment_id,
                timestamp=timestamp,
                config=self.config,
                telemetry=telemetry,
                success=success,
                metrics=metrics,
                errors=errors,
                software_versions=self._get_software_versions(),
                hardware_info=self._get_hardware_info(),
                simulation_info=self.sim.get_metadata(),
            )
            
            # Save to file
            result.save_json()
            
            return result
            
        except Exception as e:
            # On error, save partial telemetry if available
            telemetry = self.recorder.get_samples()
            result = ExperimentResult(
                experiment_id=experiment_id,
                timestamp=timestamp,
                config=self.config,
                telemetry=telemetry,
                success=False,
                metrics={},
                errors=[f"{type(e).__name__}: {str(e)}"],
                software_versions=self._get_software_versions(),
                hardware_info=self._get_hardware_info(),
                simulation_info=self.sim.get_metadata(),
            )
            
            # Try to save partial result
            try:
                result.save_json()
            except Exception:
                pass  # Give up on saving if that fails too
            
            raise
        
        finally:
            # Always clean up simulation resources
            try:
                self.sim.close()
            except Exception:
                pass  # Ignore cleanup errors
    
    def _create_sample(
        self,
        tick: int,
        phase: str,
        target: np.ndarray,
        observation: np.ndarray,
    ) -> TelemetrySample:
        """Create a telemetry sample from simulation state.
        
        Args:
            tick: Control tick number (0-indexed).
            phase: Current phase name.
            target: Target position [x, y, z].
            observation: Full observation from simulation.
            
        Returns:
            Telemetry sample.
            
        Raises:
            SimulationError: If observation contains non-finite values.
        """
        if not np.isfinite(observation).all():
            raise SimulationError(
                f"Non-finite observation during {phase} at tick {tick}"
            )
        
        # Extract relevant parts of observation
        # CtrlAviary format: XYZ, quaternion, RPY, velocity, angular vel, RPM
        position = observation[0:3].tolist()
        attitude = observation[7:10].tolist()
        velocity = observation[10:13].tolist()
        
        return TelemetrySample(
            time_s=tick / self.control_hz,
            phase=phase,
            target_xyz_m=target.tolist(),
            position_xyz_m=position,
            attitude_rpy_rad=attitude,
            velocity_xyz_m_s=velocity,
            ground_contact=self.sim.get_contact_state(),
        )
    
    def _get_software_versions(self) -> dict[str, str]:
        """Get software version information.
        
        Returns:
            Dictionary with version strings.
        """
        versions = {
            "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        }
        
        for package in (
            "numpy", "scipy", "gymnasium", "pybullet", "gym-pybullet-drones",
            "pillow", "transforms3d", "cloudpickle", "farama-notifications", "typing-extensions",
        ):
            try:
                installed = distribution(package)
            except PackageNotFoundError:
                continue
            versions[package] = installed.version
            if package == "gym-pybullet-drones":
                origin = json.loads(installed.read_text("direct_url.json") or "{}")
                commit = origin.get("vcs_info", {}).get("commit_id")
                if commit:
                    versions["gym_pybullet_drones_commit"] = commit

        package_root = Path(__file__).resolve().parents[2]
        source = hashlib.sha256()
        for path in sorted(package_root.rglob("*.py")):
            source.update(path.relative_to(package_root).as_posix().encode() + b"\0")
            source.update(path.read_bytes() + b"\0")
        versions["chimera_source_sha256"] = source.hexdigest()
        try:
            git = subprocess.run(
                ["git", "status", "--porcelain=v2", "--branch"],
                cwd=package_root.parent, capture_output=True, text=True, timeout=2,
            )
            if git.returncode == 0:
                lines = git.stdout.splitlines()
                for line in lines:
                    if line.startswith("# branch.oid "):
                        versions["chimera_commit"] = line.removeprefix("# branch.oid ")
                versions["chimera_dirty"] = str(any(
                    not line.startswith("# ") for line in lines
                )).lower()
        except (OSError, subprocess.TimeoutExpired):
            pass
        return versions
    
    def _get_hardware_info(self) -> dict[str, str]:
        """Get hardware platform information.
        
        Returns:
            Dictionary with platform details.
        """
        return {
            "platform": sys.platform,
            "architecture": platform.machine(),
            "processor": platform.processor() or "unknown",
            "kernel_release": platform.release(),
        }
