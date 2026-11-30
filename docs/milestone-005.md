# Milestone 005 | Recurrent neural intervention experiments

## Objective and outcome

Milestone 005 passed its computational intervention gate on 2026-11-29.
The experiment clamps the internal modeled activity of T4a, T4b, T4c and
T4d during recurrent Flyvis updates. Five paired conditions were run on
stationary, moving and looming PyBullet fixtures and an authentic
16.5-second CHIMERA drone-camera recording.

The source flight used the 004B privileged geometry oracle. Its camera
and neural inference are experimental observations. The 004A and 004A-R
neural detection gates and the 004B camera perception gate remain failed.
This experiment establishes a causal effect within the selected numerical
model. Biological validity and effects on flight require additional evidence.

## Audit and model interfaces

The checkout is `/home/krish/chimera` under WSL2 Ubuntu with separate
Python 3.12.3 physics and Flyvis environments. At the audit it had 7
modified tracked files and 19 untracked research files. The source
checkpoint, prior studies, and Kiro specifications were retained.

The local WSL allocation has 12 logical CPUs and about 7.5 GiB RAM.
The study uses one CPU thread and deterministic PyTorch algorithms.
No dependencies were added. The existing Flyvis environment passes
`pip check`. The physics environment retains its documented upstream
research dependency and setuptools metadata limitations.

The existing `FlyvisInference` loader verifies Flyvis 1.2.0, official
pretrained model `flow/0000/000`, checkpoint `chkpts/chkpt_00000`,
archive, configuration and connectome hashes. Its graph has 45,669 nodes
and 1,513,231 modeled edges. Checkpoint SHA-256 is
`d0e42857e738d0315897c2d50fde9eb3fb1a3fb1f071d55dfc13d53d72bccc3f`.

The installed network exposes the following interfaces.

- `register_state_hook` receives a state and can replace its activity.
- `clear_state_hooks` removes hooks.
- `steady_state` reconstructs an intact gray adaptation state.
- `simulate(..., initial_state=...)` advances the recurrent computation.
- Connectome node and edge tables identify upstream labels, coordinates and connections.
- `param_api` exposes raw parameters and their readers. The version-specific
  `_param_api` exposes derived effective weights used to select nonzero outgoing edges.

The initial topology inspection attempted to read derived weights through
the raw parameter interface and raised a KeyError. The final adapter uses
the inspected derived interface. That access is confined to the version-pinned
adapter and recorded in implementation provenance.

[Flyvis network implementation](https://github.com/TuragaLab/flyvis/blob/v1.2.0/flyvis/network/network.py)
[Flyvis dynamics](https://github.com/TuragaLab/flyvis/blob/v1.2.0/flyvis/network/dynamics.py)

## Exact intervention

The [fixed protocol](milestone-005-protocol.json) selected all 721 modeled
nodes in each of T4a, T4b, T4c and T4d before the paired measurements.
Each condition begins with a fresh one-second gray adaptation at
luminance 0.5. Adaptation receives no intervention.

The intervention hook operates in `Network._state_api`, after each
Euler update and before outgoing source and target states are gathered.
During the selected window it clones `state.nodes.activity` and assigns
zero to the selected internal states. Subsequent integration steps use
those states in weighted, rectified synaptic currents. State parameters
and checkpoint files are unchanged.

This is an idealized activity clamp. Zero activity also produces zero
rectified outgoing activity in these dynamics during the clamped interval.
It does not reproduce the mechanisms or specificity of an experimental
intervention in a living animal.

The intact condition uses the original `FlyvisInference.predict` API.
The sham uses the same adaptation and state hook as the intervention,
including cloning, with no clamp assignment. The hook is cleared in a
`finally` block. Every call hashes model parameters and buffers before
and after computation and restores their snapshot if unexpected mutation
occurs. Each new call reconstructs adaptation and overwrites stimulus
buffers. A post-intervention intact run tests restoration behavior.

Windows use original frame timestamps and the half-open rule
`start_s <= timestamp < end_s`. The fixtures use [0.15, 0.50) s,
selecting 21 frames. The drone sequence uses [5, 8) s, selecting 180
frames. The hook runs once per input update, after adaptation. An imposed
change appears in the selected response row. The earliest propagated
change in a non-forced neuron can appear in the following response row.

Labels and windows can be configured through `Intervention`. The
command accepts `--cell-types`. Tests also execute a T5a clamp at 0.25
over a different window and verify its recorded settings. There is no
threshold selection, learned detector, or held-out task score in 005.

## Measured paired effects

Artifacts are in
[`runs/neural/milestone-005.20261129`](../runs/neural/milestone-005.20261129).
Each input has intact, sham, intervened, restored-intact and repeated-
intervention archives. Every archive is finite and retains its source clock.

The directly forced group contains 2,884 T4 nodes. The non-forced group
with nonzero incoming edges from those nodes contains 8,652 nodes across
C3, CT1(M10), Mi12, Mi9, T5a-d, TmY14, TmY15, TmY18 and TmY4.
The other 34,133 nodes may receive effects through longer recurrent paths.
These are structural groups derived from the pinned model.

| Visual recording | Frames | Forced-group paired RMSE | Non-forced one-hop paired RMSE | Other non-forced paired RMSE |
| --- | ---: | ---: | ---: | ---: |
| Stationary fixture | 40 | 0.147393 | 0.065169 | 0.018395 |
| Moving fixture | 40 | 0.156442 | 0.072039 | 0.019427 |
| Looming fixture | 40 | 0.151751 | 0.067217 | 0.018415 |
| 004B dimmed solid obstacle | 990 | 0.088861 | 0.044348 | 0.012944 |

RMSE is the square root of the mean squared intervened-minus-intact
activity difference over every frame and node in that group. Units are
the model's continuous activity units. The report also includes active,
pre-window and post-window distributions, signed mean differences, mean
absolute differences, 5th/50th/95th percentiles, and per-cell-type summaries.

All four sham activity matrices matched intact exactly. All four restored
intact matrices matched the initial intact matrix exactly. All four repeated
interventions matched their first intervention exactly. Internal clamp
error was zero and all weights/buffers matched their original digest.

Non-forced activity first changed at fixture index 9, or 0.166667 s,
one update after clamping began at index 8. In the authentic camera
sequence it first changed at index 300, or 5.016667 s, one update after
the first clamp at 5 s. Before the intervention, every group had zero
paired RMSE. The new camera intact matrix also matched the previously
recorded 004B activity exactly.

These changes support a computational causal effect of the imposed state
clamp. The one-hop graph set does not identify an exclusive causal pathway
because recurrence and other inputs remain active. The samples, cells and
frames are dependent. Distribution counts are descriptive and do not supply
independent-trial confidence intervals. The stationary response change also
shows that an intervention effect alone establishes no motion selectivity
or perception improvement.

[Camera comparison plot](../runs/neural/milestone-005.20261129/drone_camera/comparison.png)
[Camera manifest](../runs/neural/milestone-005.20261129/drone_camera/report.json)

## Computation and memory

| Recording | Intact | Sham | Intervention | Restored intact | Repeated intervention |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stationary | 0.965 s | 0.943 s | 0.976 s | 0.959 s | 1.050 s |
| Moving | 0.960 s | 0.934 s | 1.004 s | 0.921 s | 1.074 s |
| Looming | 1.071 s | 1.231 s | 1.257 s | 1.232 s | 1.211 s |
| Drone camera | 10.473 s | 9.549 s | 9.600 s | 8.685 s | 8.650 s |

These wall-clock inference times include gray adaptation, hook execution
and the trailing parameter audit. Initial parameter snapshotting occurs
before the inference timer. The complete study took 114.12 external
wall-clock seconds. Its internal measurement through exports was
113.603 s and model loading took 7.905 s. External peak RSS was
2,185,872 KiB, approximately 2.08 GiB.

RSS is the process-lifetime high-water mark and includes earlier conditions.
It is not incremental per-condition allocation. Full matrices are held in
memory and written to compressed archives. The complete study occupies
852,343,750 bytes. Other validation processes were running during this
measurement, so the timings describe this local run. They establish no
real-time guarantee.

## Artifact and embodiment contracts

`chimera.neural-intervention/1.0` records the population, clamp value,
mode, window and schema. `chimera.surgical-experiment/1.0` links the
baseline experiment ID, camera and report checksums, model identity,
selection, five condition archives, internal hook evidence, numerical
comparisons, measured resources and validation checks. Full observations
reuse `chimera.neural-observation/1.0`.

The original flight report stays at its original location. The analysis
writes a new `flight-linked.json` with rebased existing artifact paths
and a checksum-linked `artifacts.neural_surgery` entry. Physics-environment
code can inspect it with `load_surgery` and `SurgicalExperiment.condition`
without importing Flyvis or torch. This extends Kiro's recorded experiment
format and preserves its flight telemetry and metrics.

`SensoryModel`, `NeuralSignals` and `RecordedBody` define the sensory
adapter and non-actuating observation contracts. Each body supplies named
state variables, units and timestamps. Each model adapter supplies named
signals, source identity, model identity and timestamps. A new body can
provide its own `RecordedBody` instead of using the included quadcopter
telemetry adapter.

The probe joins each camera response to the most recent recorded body
sample at or before its timestamp. It preserves the sample age and rejects
gaps beyond the declared control interval. The 990-frame drone probe has
a maximum sample age of 0.016667 s. Its body values are original 48 Hz
telemetry, without interpolation. Both neural conditions refer to the same
recorded flight.

A future sensorimotor loop would need a defined readout and policy,
independent task validation, measured latency and stability, and controlled
closed-loop tests with causal motor interventions and appropriate safeguards.

## Reproduce

Use the existing environments and official pretrained download documented
in [003A](milestone-003a.md). Run from the repository root.

```bash
export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"
study="runs/neural/milestone-005-reproduction"
.venv-flyvis/bin/python -m chimera.backend.experiments.surgery_experiment \
  --camera runs/vision/milestone-004b.gojWiK/results/held-out/solid_dim/camera.npz \
  --experiment runs/vision/milestone-004b.gojWiK/results/held-out/solid_dim/flight.json \
  --output-dir "$study"
```

Choose a new output directory on every execution. Existing destinations fail
without overwriting them. A failed run can leave partial new output folders.
A complete run publishes `study.json` and per-trial validation records.

If the ignored inputs are absent in a fresh checkout, generate the fixture
archives with `python -m chimera.vision.fixtures` in the physics environment
and regenerate a 004B study using its [reproduction guide](milestone-004b.md).
Pass the new solid_dim camera and flight report paths to the command above.
No new biological or physics dependencies are needed.

Read the linked result from the physics environment.

```python
from pathlib import Path
from chimera.backend.experiments.surgical_artifacts import load_surgery

study = load_surgery(Path(
    "runs/neural/milestone-005.20261129/drone_camera/flight-linked.json"
))
print(study.record["validation"])
activity = study.condition("intervened")
print(activity.activity.shape)
```

For a different documented population, supply labels such as
`--cell-types T5a T5b T5c T5d`. Window and magnitude are available through
the typed Python `Intervention` configuration used by `run_trial`.

## Validation and preservation

The physics suite passed 75 tests in 17.815 s. The isolated Flyvis suite
passed 14 tests in 95.495 s. Together they preserve the prior 75 tests and
add 14 tests, for 89 passing tests and zero failures.

```bash
env -u DISPLAY -u WAYLAND_DISPLAY PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -B -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" \
  .venv-flyvis/bin/python -B -m unittest discover -s tests/neural -v
```

New tests cover internal clamping, the first unforced downstream change,
exact sham and restoration, repeated intervention, T5 settings, missing
types, incompatible checkpoint identity, invalid settings and timing,
cleanup after a deliberately injected integration exception, corrupt
artifact references, preserved output destinations and causal body-state
alignment. Fixture tests generate their own real PyBullet recordings.

All 20 new condition archives were loaded through the portable manifest
reader and their checksums, clocks, source references and hook evidence
were verified. The pre-existing research set contains 478 files excluding
the model download/cache directory. Its aggregate path-and-content digest
before and after this milestone was
`3b77eab54d5230b5e1e944969e588c372c65affca1c661c7ca3ca8517e8a6e69`.
The preserved set includes negative findings, original flight reports,
raw recordings, and the partial 004B attempt.

## Milestone 006 handoff

Each trial exports `browser.json`, `report.json`, `comparison.png`,
`camera-atlas.png`, and, for the drone sequence,
`embodiment-probe.json`. The browser JSON is about 20 KB per fixture
and 306,815 bytes for the 990-frame camera run. Native neural summary
traces retain the 60 Hz clock. The image atlas samples authentic frames
at 5 Hz with exact original frame indices and timestamps.

These compact assets can be displayed without serving the full neural
matrices or loading Flyvis in a browser. Keep referenced compact assets
together when moving them. Source recordings and full condition arrays
remain checksum-linked research artifacts. The assets support playback,
before/after neural comparisons, window highlighting, recorded body-state
inspection and provenance display.

## Contributions and changed files

Kiro's specifications, steering documents, original experiment scaffolding
and mock tests are preserved. Codex implemented this milestone's intervention
adapter, portable contracts, analysis, artifact integration, tests and
documentation. Third-party details are in [THIRD_PARTY.md](../THIRD_PARTY.md).

New source files are `chimera/neural/interventions.py`,
`chimera/neural/surgery.py`, `chimera/neural/surgery_analysis.py`,
`chimera/neural/embodiment.py`,
`chimera/backend/experiments/surgical_artifacts.py`, and
`chimera/backend/experiments/surgery_experiment.py`.
New tests are `tests/backend/test_surgery_contract.py` and
`tests/neural/test_surgery_integration.py`. New documents are this guide
and `docs/milestone-005-protocol.json`. Additive updates were made to
`README.md`, `THIRD_PARTY.md`, and the three
`.kiro/specs/chimera/` requirement, design and task documents.
