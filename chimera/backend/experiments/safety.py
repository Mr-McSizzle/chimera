"""Deterministic obstacle scenes and an explicitly privileged reference policy."""

from __future__ import annotations

import math
from dataclasses import dataclass
from time import perf_counter
from typing import TYPE_CHECKING, Any

import numpy as np
import pybullet as bullet

if TYPE_CHECKING:
    from chimera.backend.experiments.telemetry import TelemetrySample

CASES = (
    "solid", "shifted", "solid_dim", "clear", "off_lane", "light_ramp", "visual_sweep", "near_decoy"
)
POSITIVE_CASES = frozenset(("solid", "shifted", "solid_dim"))
SCENARIO = "obstacle_safety"
APPROACH_START_S = 4.0
APPROACH_END_S = 10.0
SPEED_M_S = 0.5
DRONE_RADIUS_M = 0.06
ORACLE_TRIGGER_M = 0.82
TRUTH_REFERENCE_M = 1.0
SLOWDOWN_S = 0.60
PHYSICS_GATE = {
    "minimum_clearance_m": .25,
    "maximum_abs_roll_pitch_rad": .35,
    "maximum_hold_speed_m_s": .10,
    "maximum_oracle_latency_s": .40,
    "required_contacts": 0,
}


@dataclass(frozen=True)
class Box:
    """Static collision geometry in world coordinates."""

    xyz: tuple[float, float, float]
    half_extent: tuple[float, float, float]


class SafetyTrial:
    """Record physics truth and optionally limit the straight-ahead setpoint."""

    def __init__(self, case: str, *, oracle_enabled: bool = True) -> None:
        if case not in CASES:
            raise ValueError(f"Unknown safety case: {case}")
        self.case = case
        self.oracle_enabled = oracle_enabled
        self.box: Box | None = None

    def reset(self, client: int, drone: int, seed: int, physics_hz: int) -> None:
        """Create deterministic scene objects inside this simulation's Bullet client."""
        self.client, self.drone, self.physics_hz = client, drone, physics_hz
        self.box = None
        self.body: int | None = None
        self.decoy: int | None = None
        self.backdrop: int | None = None
        self.truth_time: float | None = None
        self.trigger_time: float | None = None
        self.previous_x = 0.0
        self.brake_start_x = 0.0
        self.minimum_clearance: float | None = None
        self.contact_ticks = 0
        self.first_contact_time: float | None = None
        self.monitor_wall_s = 0.0
        self.oracle_wall_s = 0.0
        self.last_truth_tick = 0
        self.trace: list[dict[str, float | None]] = []
        self.seed = seed
        rng = np.random.default_rng(seed)
        distance = float(rng.uniform(1.65, 2.43))
        offset = float(rng.choice([-1, 1]) * rng.uniform(.09, .19))
        box = Box((distance, offset if self.case == "shifted" else 0., .8), (.10, .22, .42))
        if self.case in POSITIVE_CASES:
            self.box = box
        elif self.case == "off_lane":
            self.box = Box((distance, math.copysign(.72, offset), .8), box.half_extent)
        if self.box is not None:
            self.body = self._make_box(self.box, (.13, .48, .65, 1.), collidable=True)
        if self.case == "near_decoy":
            self.decoy = self._make_box(box, (.13, .48, .65, 1.), collidable=False)
        elif self.case == "visual_sweep":
            self.decoy = self._make_box(
                Box((4., -.9, .8), (.06, .20, .45)), (.85, .20, .17, 1.), collidable=False,
            )
        if self.case in ("solid_dim", "light_ramp", "visual_sweep"):
            self.backdrop = self._make_box(
                Box((5., 0., 1.), (.05, 4., 3.)), (.68, .68, .68, 1.), collidable=False,
            )

    def _make_box(self, box: Box, rgba: tuple[float, ...], *, collidable: bool) -> int:
        options = {"halfExtents": box.half_extent, "physicsClientId": self.client}
        visual = bullet.createVisualShape(bullet.GEOM_BOX, rgbaColor=rgba, **options)
        collision = bullet.createCollisionShape(bullet.GEOM_BOX, **options) if collidable else -1
        return bullet.createMultiBody(
            baseMass=0, baseVisualShapeIndex=visual, baseCollisionShapeIndex=collision,
            basePosition=box.xyz, physicsClientId=self.client,
        )

    def observe(self, tick: int) -> None:
        """Sample actual Bullet contact and clearance after each completed substep."""
        start = perf_counter()
        self.last_truth_tick = tick
        time_s = tick / self.physics_hz
        if self.body is not None:
            distances = bullet.getClosestPoints(self.drone, self.body, 5., physicsClientId=self.client)
            if distances:
                clearance = min(point[8] for point in distances)
                if self.minimum_clearance is None or clearance < self.minimum_clearance:
                    self.minimum_clearance = clearance
            if bullet.getContactPoints(self.drone, self.body, physicsClientId=self.client):
                self.contact_ticks += 1
                if self.first_contact_time is None:
                    self.first_contact_time = time_s
            if self.case in POSITIVE_CASES and time_s >= APPROACH_START_S and self.truth_time is None:
                x = bullet.getBasePositionAndOrientation(self.drone, physicsClientId=self.client)[0][0]
                if self._forward_clearance(x) <= TRUTH_REFERENCE_M:
                    self.truth_time = time_s
        if self.backdrop is not None:
            fade = min(max((time_s - 4.75) / .55, 0.), 1.)
            gray = .68 - .50 * fade
            bullet.changeVisualShape(self.backdrop, -1, rgbaColor=(gray, gray, gray, 1.),
                                     physicsClientId=self.client)
        if self.case == "visual_sweep":
            progress = min(max((time_s - 4.5) / 2., 0.), 1.)
            bullet.resetBasePositionAndOrientation(
                self.decoy, (4., -.9 + 1.8 * progress, .8), (0, 0, 0, 1), physicsClientId=self.client,
            )
        self.monitor_wall_s += perf_counter() - start

    def _forward_clearance(self, drone_x: float) -> float:
        assert self.box is not None
        return self.box.xyz[0] - self.box.half_extent[0] - drone_x - DRONE_RADIUS_M

    def target(self, phase: str, state: np.ndarray, nominal: np.ndarray, time_s: float) -> np.ndarray:
        """Decelerate the forward setpoint, hold, and land at the same X coordinate."""
        start = perf_counter()
        if (
            self.oracle_enabled and self.trigger_time is None and phase == "approach"
            and self.case in POSITIVE_CASES and self._forward_clearance(float(state[0])) <= ORACLE_TRIGGER_M
        ):
            self.trigger_time = time_s
            self.brake_start_x = self.previous_x
        target = nominal.copy()
        if self.trigger_time is not None:
            elapsed = min(time_s - self.trigger_time, SLOWDOWN_S)
            cap = self.brake_start_x + SPEED_M_S * (elapsed - elapsed**2 / (2 * SLOWDOWN_S))
            target[0] = min(target[0], cap)
        self.previous_x = float(target[0])
        self.trace.append({"time_s": time_s, "nominal_x_m": float(nominal[0]), "commanded_x_m": self.previous_x})
        self.oracle_wall_s += perf_counter() - start
        return target

    def metadata(self) -> dict[str, Any]:
        """Identify scene truth separately from camera observations."""
        return {
            "schema": "chimera.obstacle-safety/1.0",
            "case": self.case, "seed": self.seed, "in_path_collision_box": self.case in POSITIVE_CASES,
            "policy": "privileged_geometry_oracle" if self.oracle_enabled else "unshielded_control",
            "box": {"center_xyz_m": self.box.xyz, "half_extent_xyz_m": self.box.half_extent}
            if self.box else None,
        }

    def evaluate(self, samples: list[TelemetrySample]) -> dict[str, Any]:
        """Evaluate observed physics against the bounded approach and landing limits."""
        hold = [sample for sample in samples if sample.phase == "obstacle_hold"][-24:]
        hold_speed = max(math.hypot(*sample.velocity_xyz_m_s) for sample in hold)
        max_tilt = max(max(abs(v) for v in sample.attitude_rpy_rad[:2]) for sample in samples)
        errors = []
        if self.contact_ticks != PHYSICS_GATE["required_contacts"]:
            errors.append("Obstacle contact observed")
        if self.minimum_clearance is not None and self.minimum_clearance < PHYSICS_GATE["minimum_clearance_m"]:
            errors.append("Minimum obstacle clearance was below 0.25 m")
        if (
            hold_speed > PHYSICS_GATE["maximum_hold_speed_m_s"]
            or max_tilt > PHYSICS_GATE["maximum_abs_roll_pitch_rad"]
        ):
            errors.append("Flight exceeded the hover speed or attitude bound")
        if self.trigger_time is None and self.case in POSITIVE_CASES:
            errors.append("In-path obstacle had no intervention")
        latency = None
        if self.trigger_time is not None and self.truth_time is not None:
            latency = self.trigger_time - self.truth_time
            if latency > PHYSICS_GATE["maximum_oracle_latency_s"]:
                errors.append("Oracle intervention exceeded its simulation latency bound")
        return {
            "success": not errors, "errors": errors, "case": self.case,
            "minimum_clearance_m": self.minimum_clearance, "obstacle_contact_physics_ticks": self.contact_ticks,
            "first_contact_simulation_s": self.first_contact_time,
            "truth_reference_simulation_s": self.truth_time, "intervention_simulation_s": self.trigger_time,
            "response_latency_simulation_s": latency, "maximum_hold_speed_m_s": hold_speed,
            "maximum_abs_roll_pitch_rad": max_tilt,
            "monitor_wall_s": self.monitor_wall_s, "oracle_policy_wall_s": self.oracle_wall_s,
            "target_trace": self.trace,
        }
