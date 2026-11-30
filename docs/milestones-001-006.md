# CHIMERA

Bio-inspired neural flight simulation and experimentation laboratory.

## Interactive laboratory · Milestone 006

Open real recorded flight, camera and Flyvis Neural Surgery experiments in the
React/Three.js laboratory. The interface includes intact/sham/intervened
comparisons, original provenance, and earlier failed detection results.

Use Node 22.12+ and run the following commands from this repository.

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173/`. For a production preview, use
`npm run build` and `npm run preview -- --port 4173`. The bundled compact
recordings support replay independently of the Python inference environments.
See [Milestone 006](milestone-006.md) for the WSL runtime, export, tests,
actual screenshots and limitations.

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

CHIMERA is MIT-licensed. See [LICENSE](../LICENSE) and
[THIRD_PARTY.md](../THIRD_PARTY.md) for upstream attribution and license details.

## Milestone 002

The experiment runner now drives the same Crazyflie 2.x physics and upstream
PID controller through a headless PyBullet adapter. Kiro's scenario registry
supplies the start position, targets, phase timing, and acceptance criteria.
The runner commands zero RPM after the first ground contact in the landing
phase. The Milestone 001 command and telemetry format remain available above.

From the repository root, use the Python 3.12 virtual environment from the
install instructions to run the example and repeat it with the same inputs.

```bash
source .venv/bin/activate
python -m chimera.backend.experiments.cli --config configs/milestone-002-hover.json
python -m chimera.backend.experiments.cli --config configs/milestone-002-hover.json --output runs/milestone-002-hover-repeat.json
python -m chimera.backend.experiments.cli --scenario milestone_001 --controller pid --seed 0 --output runs/milestone-002-waypoints.json
python -m chimera.backend.experiments.cli --scenario square_pattern --controller pid --seed 42 --output runs/milestone-002-square.json
python -m unittest discover -s tests -v
```

The CLI uses the real PyBullet backend in DIRECT mode, which needs no display.
The default flight is `hover_test` with PID stabilization, seed 42, and 240 Hz
physics at 48 Hz control. `square_pattern` is also available. Use
`--physics-hz` and `--control-hz` to override the rates. The physics rate
must be an integer multiple of the control rate, and each phase must span
whole control ticks. Paths in config files are relative to the working
directory. The CLI exits with status 1 after saving a completed flight that
fails its scenario criteria. The built-in scenarios check takeoff and waypoint
settling, the full hover where present, and the final half-second of ground
contact on the pad.

Each experiment JSON report includes `config`, `telemetry`, `metrics`,
`errors`, and `success`. `simulation_info` identifies the backend, model,
rates, and reset seed. The report also records installed package versions,
the upstream revision when available, platform information, and the CHIMERA
source hash. In a Git checkout it records HEAD and whether the checkout was
dirty. Telemetry uses the same per-sample fields and SI units as Milestone 001,
with attitude represented as roll, pitch, and yaw in radians. The simulated
timestamps are based on control ticks. The run ID and UTC creation time
identify the individual report.

Compare the two saved hover traces and their metrics on the same installation.

```bash
python - <<'PY'
import json
from pathlib import Path

first = json.loads(Path("runs/milestone-002-hover.json").read_text())
repeat = json.loads(Path("runs/milestone-002-hover-repeat.json").read_text())
assert first["success"] and repeat["success"]
assert first["telemetry"] == repeat["telemetry"]
assert first["metrics"] == repeat["metrics"]
print(f"Matched {len(first['telemetry'])} telemetry samples and all metrics.")
PY
```

The seed is forwarded to Gymnasium's reset. These scenarios have fixed
geometry and no randomized disturbances, so varying the seed does not imply a
different trajectory. Repeatability was tested on x86-64 WSL2 Ubuntu with
Python 3.12.3 and PyBullet 3.2.7 built from source. Cross-platform equality
has not been established. The install's `pip check` reports upstream research
packages that CHIMERA omits and an upstream setuptools minimum
above the pinned build version. The experiment path uses the existing
dependency pins.

CHIMERA is a simulation-only research platform. These PyBullet results have
not been validated against real-world flight data. This milestone covers
scripted flight and PID stabilization. Biological visual processing is
outside the experiment path.

## Milestone 003A

The standalone Flyvis benchmark uses a separate Python environment and
records raw responses from an official pretrained model to three controlled
visual stimuli. See the [neural experiment guide](milestone-003a.md)
for setup, model provenance, the inference API, and replay commands.

## Milestone 003B

Experiments can opt in to headless RGB capture at 60 Hz on the physics
clock. The resulting archives can be loaded in the separate Flyvis
environment. See the [virtual camera guide](milestone-003b.md)
for fixture commands, schema details, and offline inference.

## Milestone 003C

Saved experiments can link versioned Flyvis observation archives and
load them from the physics environment. See the
[neural observation guide](milestone-003c.md) for the command and
validation results.

## Milestone 005

Offline neural surgery uses Flyvis's recurrent state hooks to compare intact,
sham and clamped model responses on recorded visual inputs. Full activities,
checksums, restored-model checks and compact playback assets are described
in the [neural surgery guide](milestone-005.md). The experiment measures
causal changes inside the numerical visual model.
