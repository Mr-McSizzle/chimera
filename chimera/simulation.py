"""Run the fixed Milestone 001 route in the upstream Crazyflie 2.x model."""

from dataclasses import dataclass
import time

from gym_pybullet_drones.control.DSLPIDControl import DSLPIDControl
from gym_pybullet_drones.envs.CtrlAviary import CtrlAviary
from gym_pybullet_drones.utils.enums import DroneModel, Physics
import numpy as np
import pybullet as bullet

PHYSICS_HZ = 240
CONTROL_HZ = 48
# The upstream CF2X collision cylinder is 25 mm tall and centered on the body.
START_POSITION = (0.0, 0.0, 0.0125)
HOVER_POSITION = (0.0, 0.0, 1.0)
WAYPOINTS = ((0.75, 0.0, 1.0), (0.75, 0.75, 1.0), (0.0, 0.75, 1.0), HOVER_POSITION)

# Each phase gives the goal, transition time, and total duration in seconds.
PHASES = (
    ("takeoff", HOVER_POSITION, 2, 4),
    ("hover", HOVER_POSITION, 1, 2),
    *((f"waypoint_{index}", goal, 2, 4) for index, goal in enumerate(WAYPOINTS, 1)),
    # Command below the floor to ensure contact, then leave time to settle.
    ("land", (0.0, 0.0, -0.08), 6, 7),
)


@dataclass(frozen=True)
class Sample:
    time_s: float
    phase: str
    target_xyz_m: list[float]
    position_xyz_m: list[float]
    attitude_rpy_rad: list[float]
    velocity_xyz_m_s: list[float]
    ground_contact: bool


def _sample(
    tick: int, phase: str, target: np.ndarray, state: np.ndarray, ground_contact: bool
) -> Sample:
    if not np.isfinite(state).all():
        raise RuntimeError(f"Non-finite drone state during {phase} at tick {tick}")
    # CtrlAviary observation order is XYZ, quaternion, RPY, velocity, angular
    # velocity, then applied motor RPM.
    return Sample(
        time_s=tick / CONTROL_HZ,
        phase=phase,
        target_xyz_m=target.tolist(),
        position_xyz_m=state[0:3].tolist(),
        attitude_rpy_rad=state[7:10].tolist(),
        velocity_xyz_m_s=state[10:13].tolist(),
        ground_contact=ground_contact,
    )


def run_mission(*, gui: bool = False) -> list[Sample]:
    """Return telemetry for a complete mission, or raise on a failed phase."""
    env = CtrlAviary(
        drone_model=DroneModel.CF2X,
        initial_xyzs=np.array([START_POSITION]),
        physics=Physics.PYB,
        pyb_freq=PHYSICS_HZ,
        ctrl_freq=CONTROL_HZ,
        gui=gui,
        user_debug_gui=False,
    )
    try:
        observations, _ = env.reset(seed=0)
        client = env.getPyBulletClient()
        bullet.setPhysicsEngineParameter(
            deterministicOverlappingPairs=1, physicsClientId=client
        )
        drone_id = int(env.getDroneIds()[0])
        controller = DSLPIDControl(drone_model=DroneModel.CF2X)
        previous_goal = np.array(START_POSITION)
        samples = [_sample(0, "start", previous_goal, observations[0], False)]
        motors_off = False
        start = time.monotonic()

        for phase, goal, transition_s, duration_s in PHASES:
            goal_xyz = np.array(goal)
            for phase_tick in range(1, duration_s * CONTROL_HZ + 1):
                fraction = min(phase_tick / (transition_s * CONTROL_HZ), 1.0)
                target = previous_goal + fraction * (goal_xyz - previous_goal)
                rpm = np.zeros(4)
                if not motors_off:
                    rpm, _, _ = controller.computeControlFromState(
                        control_timestep=env.CTRL_TIMESTEP,
                        state=observations[0],
                        target_pos=target,
                    )
                    if not np.isfinite(rpm).all():
                        raise RuntimeError(f"Non-finite motor command during {phase}")

                observations, _, terminated, truncated, _ = env.step(rpm.reshape(1, 4))
                if terminated or truncated:
                    raise RuntimeError(f"Simulation ended during {phase}")
                ground_contact = bool(
                    bullet.getContactPoints(
                        bodyA=drone_id, bodyB=env.PLANE_ID, physicsClientId=client
                    )
                )
                if phase == "land" and ground_contact:
                    motors_off = True

                sample = _sample(len(samples), phase, target, observations[0], ground_contact)
                samples.append(sample)
                if gui:
                    time.sleep(max(0.0, start + sample.time_s - time.monotonic()))

            speed = np.linalg.norm(sample.velocity_xyz_m_s)
            if phase == "land":
                pad_error = np.linalg.norm(sample.position_xyz_m[:2])
                if not ground_contact or pad_error > 0.10 or speed > 0.05:
                    raise RuntimeError("Drone did not come to rest on the landing pad")
            else:
                goal_error = np.linalg.norm(observations[0, :3] - goal_xyz)
                if ground_contact or goal_error > 0.10 or speed > 0.15:
                    raise RuntimeError(f"Drone did not settle at the {phase} goal")
            previous_goal = goal_xyz

        return samples
    finally:
        if bullet.isConnected(env.getPyBulletClient()):
            env.close()
