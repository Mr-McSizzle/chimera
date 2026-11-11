# Milestone 003C | Neural observation pipeline

A saved CHIMERA camera archive can be processed in the separate Flyvis
environment. The resulting neural observation can be linked to the flight
report and loaded from the physics environment using NumPy. The workflow
uses the existing PyBullet capture, RGB-to-luminance conversion, and
pretrained Flyvis inference. It is an offline analysis step.

## Process a saved experiment

Use the camera and flight report produced by the
[Milestone 003B capture workflow](milestone-003b.md). The following commands
copy the report to a new run directory and attach the neural observation
to that copy.

```bash
run_dir=$(mktemp -d "$PWD/runs/neural/milestone-003c.XXXXXX")
cp runs/vision/milestone-003b/hover-telemetry.json "$run_dir/hover-experiment.json"
export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"
.venv-flyvis/bin/python -m chimera.neural.camera \
  runs/vision/milestone-003b/hover-camera.npz \
  --output "$run_dir/hover-activity.npz" \
  --experiment "$run_dir/hover-experiment.json"

.venv/bin/python - "$run_dir/hover-experiment.json" <<'PY'
import sys
from pathlib import Path

from chimera.backend.experiments.artifacts import load_neural_observation

observation = load_neural_observation(Path(sys.argv[1]))
print(observation.activity.shape, observation.simulation_time_s[[0, -1]])
PY
```

The same camera command without `--experiment` processes a standalone
fixture. `process_camera(camera, output, data_dir=..., experiment=...)`
provides the corresponding Python API in the Flyvis environment.
`NeuralObservation.load(path)` reads versioned standalone archives in
either environment. Existing 003B camera archives are valid inputs.

## Archive and report contracts

`chimera.neural-observation/1.0` is a compressed NPZ readable with
`allow_pickle=False`. It contains the following arrays.

| Key | Meaning |
|---|---|
| `physics_tick`, `simulation_time_s` | Original camera clock arrays in camera frame order |
| `luminance` | Normalized float32 array `[T, 721]` |
| `input_uv` | Upstream photoreceptor lattice coordinates in input order |
| `activity` | Float32 continuous Flyvis node state `[T, node_count]` |
| `node_index`, `node_type` | Upstream model node IDs and type labels in activity column order |
| `metadata_json` | Schema, frame count, timestep, original camera metadata and archive SHA-256, conversion version and parameters, model and weight identities, runtime and processing provenance |

RGB frames use the 003B central-square hex sampling and Rec.709 luma
conversion. A frame's response row follows one model update at the
camera interval after the one-second gray initialization. At 60 Hz the
timestep is 1/60 s. The native clock validator rejects gaps, duplicate
ticks, out-of-order frames, mismatched timestamps, and incompatible rates.
Attachment also checks the camera's experiment ID, scenario, controller,
seed, and rates and verifies the frame count through the final flight
timestamp. This catches a missing tail even if the remaining frames
form a valid contiguous sequence.

The only addition to the flight report is
`artifacts.neural_observation`. Its keys are `schema`, `path`, `sha256`,
`camera_archive_sha256`, and `frame_count`. The path is relative to the
report directory. Keep that layout when moving the report and archive.
The loader verifies the archive hash, the observation schema, and the
camera provenance against the report. Flight telemetry retains its
original size and contents.

Run attachment after the flight report has been saved. A linked run
requires a new output path. The command publishes the complete NPZ first,
then replaces the report atomically. A failed attachment leaves the
existing report intact. If the archive was written before the report
update failed, it can be linked after correcting the issue with
`attach_neural_observation(report_path, artifact_path)`. Corrupt input
archives, incompatible clocks, and missing or unverified weights produce
an error before publishing any output.

## Validation and limits

Two independent CPU processes consumed the full saved hover sequence.
All seven arrays matched exactly, including the `840 × 45,669` activity
matrix. The first and last rows align with ticks 4 and 3360 at 0.0166667 s
and 14 s of simulation time. Wall-clock metadata varied by run. The
physics environment resolved the artifact through the experiment report
and verified its hash. A fresh camera-off hover matched the pre-003C
flight telemetry, metrics, and simulation metadata exactly.

| Full hover run | Inference with gray adaptation | Total command wall time | Peak process RSS | Compressed archive |
|---|---:|---:|---:|---:|
| First | 7.531 s | 28.29 s | 1,272,012 KiB | 131,745,147 bytes |
| Replay | 8.379 s | 26.38 s | 1,271,644 KiB | 131,745,152 bytes |

Total command wall time and peak resident memory were measured with
`/usr/bin/time` on x86-64 WSL2. Archive metadata records camera loading,
model loading, conversion and inference wall times separately from
simulation time. Its RSS figure is the process lifetime peak up to
export. In a reused Python process it can include prior work. The pipeline
holds full sequences in memory. These are offline benchmark timings on
one pinned single-thread CPU installation.

Each of the three rendered fixtures produced finite `40 × 45,669`
activity. The first response row matched across all three because their
first rendered frame was identical. Reprocessing the moving fixture
reproduced its activity exactly.

| Fixture pair | All-node activity RMSE | T4a RMSE | T5a RMSE |
|---|---:|---:|---:|
| Stationary / translating | 0.09528 | 0.09404 | 0.09919 |
| Stationary / looming | 0.09742 | 0.11203 | 0.09061 |
| Translating / looming | 0.13579 | 0.12929 | 0.13349 |

T4a and T5a are labels from the pinned Flyvis node table. These RMSEs
describe differences over nodes and frames for these specific inputs.
The translation and expansion stimuli change contrast across space and
time. Establishing direction or looming selectivity would require
controlled comparisons over direction, speed, contrast, and apparent
size, with a prespecified readout and validation against suitable
reference responses. Exact numerical replay has been verified on the
local CPU build.

To regenerate and run the rendered fixtures, use the fixture command in
the 003B guide and the camera consumer above without `--experiment`.
Run both suites with the existing environments.

```bash
.venv/bin/python -m unittest discover -s tests -v
FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" \
  .venv-flyvis/bin/python -m unittest discover -s tests/neural -v
```

The physics suite passed 56 tests in 14.441 s. The Flyvis suite passed
6 tests in 60.966 s. The Flyvis fixture test launches PyBullet using
`.venv/bin/python` by default. Set `CHIMERA_PHYSICS_PYTHON` to use another
compatible interpreter. Each process imports only its own physics or
neural dependencies.
