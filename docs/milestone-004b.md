# Milestone 004B | Simulation obstacle safety baseline

## Scope and prior evidence

The 004A and 004A-R reports remain the record of the failed neural
gates. The 004A-R outward-moment readout detected 3/8 looming cases
with 7/48 false positives. Its image expansion baseline detected 8/8
with 10/48 false positives. The protocol discrepancy remains recorded
in the [004A-R guide](milestone-004a-r.md). The 004B detector uses a new
depth-image calibration.

The experiment has three separate roles. A privileged geometry oracle
shapes the setpoint for the physics validation flights. A camera-only
detector is evaluated in shadow mode on their recorded depth images.
Flyvis processes RGB recordings offline for descriptive comparison.
The existing Crazyflie rigid-body dynamics and PID stabilization are
used throughout.

The audit found separate Python 3.12.3 environments and roughly 1.2 GiB
of existing results under the ignored `runs/` directory. The largest
project-generated archives were the two 003C hover observations at
about 132 MB each. The Flyvis environment passed `pip check`.
The physics environment still reports the documented upstream
gym-pybullet-drones research dependencies and setuptools discrepancy.
The study used the installed packages.

## Protocol and metrics

The [frozen protocol](milestone-004b-protocol.json) lists disjoint
calibration and held-out seeds. Each split has eight cases. Three
contain collidable in-path boxes, including a laterally shifted box and
a backdrop brightness ramp. The five controls are an empty route, a
collidable off-lane box, a background brightness ramp, a distant moving
visual panel, and a near visual-only decoy. The decoy has depth in the
render but no collision shape. It probes the gap between the visual
surface and the simulator's definition of a physical obstacle.

The runner performs takeoff, a straight approach, a 1.5 s hold, and
landing. The nominal forward setpoint moves at 0.50 m/s. The oracle uses
the registered collidable in-path geometry and drone X position. It
intervenes at 0.82 m of analytic forward clearance from the drone's
0.06 m collision radius to the front plane of the box. It ramps the
forward setpoint speed down linearly for 0.60 s and holds the final
setpoint through hover and landing. Physics records contact and signed
surface distance with Bullet queries after every completed substep.
The 1.0 m analytic clearance crossing supplies the reference event
for simulation latency. This metric includes the different distances
used for reference and intervention, so it is not CPU latency.

The physics gate requires all held-out flights to settle, with zero
obstacle contacts, at least 0.25 m clearance from collidable boxes,
maximum absolute roll or pitch of 0.35 rad, a maximum speed of
0.10 m/s over the final half-second of the hold, and an intervention
within 0.40 simulated s of the reference event on each positive trial.
The fixed unshielded failure control tests whether the same physics
path records an actual collision.

The depth detector receives the ideal renderer depth buffer, its
camera intrinsics, and the scripted approach window. The depth archive
excludes world pose, segmentation, body IDs and collision labels.
The algorithm decodes perspective depth to axial meters and counts
pixels within 0.24 m horizontally and 0.16 m vertically of the optical
axis, and within the candidate forward range. A candidate requires
the specified support for three consecutive frames. The native depth
archive preserves TinyRenderer's one-ULP rounding at the far plane.
The decoder clips the buffer to [0,1] before metric conversion.

Calibration selects the most detections with at most one false alarm,
then fewer false alarms, earlier median confirmation and greater pixel
support. The settings are written to `calibration.json` before the
held-out flights begin. The held-out gate requires at least 75%
detection and at most 10% false alarms. Each confirmation is a
hypothetical camera intervention. It does not change the flight.
Ground truth joins the analysis only after depth scoring.

## Reproduce

From the repository root, run the study in the physics environment.
The new output directory holds the calibration, held-out flights,
camera archives, and unshielded failure control.

```bash
run_dir=$(mktemp -d "$PWD/runs/vision/milestone-004b.XXXXXX")
study="$run_dir/results"
.venv/bin/python -m chimera.backend.experiments.safety_validation --output-dir "$study"
```

To run a single case through the existing experiment CLI, use
`--scenario obstacle_safety --safety-case solid --seed 62003`.
Set a distinct `--output` path for the flight report. Optional
`--camera-output` and `--depth-output` paths export synchronized images.
The `--unshielded` flag provides the simulated failure control.

Process the dimmed solid obstacle and the visual decoy using 003C.
They were selected to contrast a physical obstruction with a
noncolliding rendered surface. The first archive can be replayed to
verify the full neural activity and clock independently.

```bash
export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"
for case in solid_dim near_decoy; do
  trial="$study/held-out/$case"
  .venv-flyvis/bin/python -m chimera.neural.camera "$trial/camera.npz" \
    --output "$trial/flyvis.npz" --experiment "$trial/flight.json"
done
trial="$study/held-out/solid_dim"
.venv-flyvis/bin/python -m chimera.neural.camera "$trial/camera.npz" \
  --output "$trial/flyvis-replay.npz"
.venv/bin/python -m chimera.neural.safety_observation \
  --study "$study" --output-dir "$study/flyvis-comparison"
```

The comparison joins checksum-verified neural archives and detector
support on the exact camera ticks. It reports the descriptive
association of pooled one-frame T5 activity change with depth support
during approach. The traces carry no detection threshold and supply
no flight commands. Pearson correlation over time samples is
descriptive because adjacent frames are dependent.

## Measured results

The recorded study is under
[`runs/vision/milestone-004b.gojWiK/results`](../runs/vision/milestone-004b.gojWiK/results).
The [evaluation](../runs/vision/milestone-004b.gojWiK/results/evaluation.json)
contains trial-level results. Each trial directory includes its flight
trajectory, seed, simulator versions, and synchronized camera data.

| Held-out metric | Measured result |
| --- | --- |
| Geometry-oracle flight gate | **PASS**, 8/8 flights |
| Oracle interventions | 3/3 in-path obstacles, 0/5 false interventions |
| Contacts in shielded flights | 0 obstacle contacts |
| Minimum clearance in the three positive trials | 0.392–0.402 m |
| Maximum hold speed and absolute roll or pitch | 0.0262 m/s and 0.123 rad |
| Oracle response from reference crossing | 0.358–0.367 simulated s |
| Depth-only perception gate | **FAIL**, 3/3 detections and 1/5 false alarms (20%) |
| Depth response from reference crossing | 0.288–0.300 simulated s |
| Depth detector computation | Median 0.132 s per 990-frame clip, excluding rendering and loading |

Calibration selected a 0.86 m range and 32 supporting pixels for
three consecutive frames, with 3/3 detections and one false alarm.
The held-out false alarm was the noncolliding near decoy. The
unshielded collision control first contacted its box at 7.65 simulated
s and accumulated 235 contact ticks, with a minimum signed clearance
of −0.0105 m. The complete calibration and held-out study including the
collision control took 141.76 wall-clock s and peaked at 446,092 KiB RSS.

The shifted trial repeated with the camera disabled and produced
identical flight telemetry and safety setpoints. The brightness ramp,
visual sweep and near decoy also matched the clear-route flight
telemetry exactly. The initial study attempt exposed a one-ULP
TinyRenderer far-plane rounding issue. Its partial artifacts remain
in `runs/vision/milestone-004b.QmqhMJ`. The completed run uses the
documented depth decoding rule.

## Flyvis observations

The [comparison artifact](../runs/vision/milestone-004b.gojWiK/results/flyvis-comparison/comparison.json)
references pretrained Flyvis 1.2.0 model `flow/0000/000`. Both linked
observations contain finite 990 × 45,669 activity arrays with their
original 60 Hz timestamps and matching physics ticks. An independent
`solid_dim` replay reproduced all seven stored arrays exactly.

| Case | Inference including adaptation | Depth confirmation (simulated) | T5 change versus depth support, Pearson r |
| --- | ---: | ---: | ---: |
| Dimmed solid obstacle | 9.700 wall-clock s | 6.150 s | −0.904 |
| Noncolliding near decoy | 8.897 wall-clock s | 6.883 s | −0.275 |

These correlations describe two trajectories. They cannot establish
selectivity, obstacle detection performance, or any causal contribution
to flight. Inference timings exclude the camera and flight computation.
The calibrated perception test used ideal renderer depth on scripted
oracle flights. Sensor noise, more diverse geometry, and camera-only
closed-loop behavior remain unmeasured. With five negative trials, a
single false alarm exceeds the 10% gate.

## Tests

The headless physics environment passed 68 tests in 23.395 s. The
isolated Flyvis environment passed 7 tests in 74.469 s. This preserves
the 71 previous tests and adds four covering real obstacle clearance,
actual collision reporting, the near-decoy false alarm, and causal
depth confirmation.

```bash
env -u DISPLAY -u WAYLAND_DISPLAY .venv/bin/python -m unittest discover -s tests -v
FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" .venv-flyvis/bin/python \
  -m unittest discover -s tests/neural -v
```
