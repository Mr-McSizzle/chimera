# CHIMERA

Bio-inspired neural flight simulation and experimentation laboratory.

## Milestone 001

Fly a scripted route with one simulated Crazyflie 2.x quadcopter on a flat
plane. The drone takes off to 1 m, hovers for 2 seconds, visits four waypoints
at 1 m altitude, and lands at its starting point. The waypoints in order are
`(0.75, 0)`, `(0.75, 0.75)`, `(0, 0.75)`, and `(0, 0)` in meters.

The backend uses the upstream `CtrlAviary` environment with the PyBullet
rigid-body solver and `DSLPIDControl` stabilization. The mission runs for
29 simulated seconds at 240 physics steps and 48 control steps per second.
All timestamps come from the control tick. The same pinned environment
produces repeatable traces, with no guarantee of bitwise equivalence across
operating systems, CPUs, or builds.

### Install on x86-64 WSL2 Ubuntu 24.04

Run these commands from the repository root using Python 3.12. PyBullet 3.2.7
builds from source for this platform, so the first install can take several
minutes. The Ubuntu packages below provide the compiler, Python headers, and
libraries for the optional GUI.

```bash
sudo apt-get update
sudo apt-get install -y build-essential git python3.12-dev python3.12-venv libgl1 libx11-6
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install pip==24.0 setuptools==80.9.0 wheel==0.45.1 poetry-core==2.2.1
python -m pip install --no-deps --no-build-isolation -r requirements.txt
```

The last command uses the pinned build tools and explicit runtime dependency
list. Upstream's package metadata covers its full research suite, including
training and plotting. The install skips that suite's dependency resolution,
so `pip check` will report unmet requirements from the upstream package.

### Run and test

```bash
python -m chimera
python -m chimera --output runs/my-flight.json
python -m chimera --gui --output runs/gui-flight.json
python -m unittest discover -s tests -v
```

Headless execution is the default. The optional PyBullet viewer needs WSLg
or another working X11/OpenGL display and runs at approximately real-time speed.
Both modes write JSON telemetry. The default file is
`runs/milestone-001.json`. It contains the physics and control rates and one
sample at reset and after each control step. Each sample has a phase,
simulated time in seconds, target and actual XYZ positions in meters,
roll/pitch/yaw in radians, XYZ velocity in m/s, and a ground-contact flag.
Position and velocity use the PyBullet world frame, with positive Z up. The
landing setpoint moves below the plane so the controller descends to contact.
After the first contact, the mission commands zero RPM and allows the drone
to settle.

Tests require a full 2-second hover and the last half-second at each
waypoint to stay within 0.10 m of the goal and below 0.15 m/s. During the
final half-second, the drone must stay in ground contact within 0.10 m of
the pad center and below 0.05 m/s. The tests also check finite, bounded
motion, fixed timestamps, and exact repeatability of two headless runs in
the same environment.

### Scope and licenses

This is a simulation-only baseline with a fixed route and perfect access to
simulated state. The selected physics mode models rigid-body motion, rotor
forces, and contact on a flat plane. It omits aerodynamic effects such as
drag and ground effect, as well as wind, sensor noise, and battery dynamics.
The tests measure simulator behavior for this route and provide no
validation against physical flight data.

CHIMERA is MIT-licensed. See [LICENSE](LICENSE) and
[THIRD_PARTY.md](THIRD_PARTY.md) for upstream attribution and license details.
