# CHIMERA

A reproducible laboratory for asking what changes when biologically grounded
visual computation receives sensory input from an artificial body.

CHIMERA combines PyBullet quadcopter physics, an official pretrained Flyvis
fruit-fly visual model, genuine internal-state interventions, and an interactive
React/Three.js research instrument. The first embodiment supplies recorded
virtual-camera observations. Neural comparisons are offline measurements.

## Explore the laboratory

Use Node 22.12+ from a clone of this repository.

```bash
cd frontend
npm ci
npm run build
npm run preview -- --port 4173
```

Open [the local laboratory](http://localhost:4173/). The compact authentic dataset
is included. Python, model weights and live inference are separate research tools.
Public hosting of this implementation is pending owner publication.

The laboratory provides measured 3D flight replay, sensory images, T4/T5 activity,
intact/sham/intervened comparisons, restoration controls, source checksums, and a
library that retains failed experiments. Every view follows simulated timestamps.
The UI labels its precomputed comparisons REPLAY.

## What was demonstrated

A pinned pretrained Flyvis model contains 45,669 modeled nodes across 65 type
labels. It represents visual-system computation constrained by biological
connectivity. Our wrapper preserves the upstream node identities and model hashes.

Milestone 005 clamps 2,884 T4a-d internal activity states using Flyvis's state hook,
after integration updates and before outgoing activity is gathered. Non-forced
model states changed on the following update. Intact/sham/restored comparisons and
repeated interventions matched exactly on four recordings.

| Experiment | Recorded finding |
| --- | --- |
| 004A pooled T5 readout | 0/8 looming detections, 0/40 false positives. Neural gate failed. |
| 004A-R outward moment | 3/8 detections, 7/48 false positives. Gate failed. |
| 004A-R classical expansion | 8/8 detections, 10/48 false positives. Gate failed. |
| 004B geometry oracle | 8/8 held-out reference flights passed with zero obstacle contacts. |
| 004B depth perception | 3/3 detections, 1/5 false alarms. Camera gate failed. |
| 005 internal intervention | Genuine recurrent-state effects with exact sham and restoration checks. |

The failed readouts exposed missed events and nuisance-triggered errors under
their registered tests. Their biological explanation remains unresolved.
The 004B camera false alarm came from a visible noncolliding decoy.

Computational causality is established within the tested numerical model.
Biological behavior, reliable camera-only safety, and neural flight-control
effects remain unvalidated. The recorded drone uses PID stabilization and the
explicitly privileged geometry oracle where applicable.

## Use or reproduce the research

[Reproducibility](docs/reproducibility.md) distinguishes the lightweight public
replay from the isolated Python research engine, official checkpoint download,
physics regeneration, neural interventions and compact data exports.
[Technical overview](docs/technical-overview.md) describes the scientific
contracts, measured evidence and interpretation limits.

```bash
# Existing pinned environments from the research setup
.venv/bin/python -m unittest discover -s tests -q
FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" \
  .venv-flyvis/bin/python -m unittest discover -s tests/neural -q
cd frontend
npm test
npm run test:e2e
```

Camera tiles display at 5 Hz and spatial samples at 4 Hz. Native neural summary
traces remain at 60 Hz. Full raw matrices and model weights stay outside Git.
The export manifest preserves original source identities and asset checksums.

## Contributions, release and licensing

Kiro authored the initial specifications, steering documents, experiment
scaffolding and mock tests. Codex extended the physics integration, neural
pipeline, experiments, intervention engine and browser laboratory.
[Contribution evidence](docs/kiro-contributions.md) identifies the actual files
and historical limits of that attribution.

[Release instructions](docs/release.md), [submission draft](docs/submission/devpost-draft.md),
and the [demo plan](docs/submission/demo-script.md) describe the owner-controlled
publication steps. The public implementation, hosted URL and video remain pending.

CHIMERA source and original generated observations use the project
[MIT license](LICENSE). [Third-party attribution](THIRD_PARTY.md) retains upstream
software, model and data provenance. Pretrained files are obtained from Turaga Lab
and retain their upstream terms. CHIMERA makes no separate weight-redistribution
license claim. The browser uses original recorded images and original schematic
geometry.

Historical implementation and installation details remain available in
[the milestone guide](docs/milestones-001-006.md) and the individual milestone
reports. The tracked root [.kiro](.kiro) directory preserves genuine Kiro work.
