# Milestone 006 | Interactive embodiment laboratory

Milestone 006 passed its local laboratory gate. The application consumes static, verified research
recordings and exposes the measured computational intervention experiments.

## Source checkpoint

Before implementation, 82 source files, including uncommitted changes and the
six tracked Kiro specification/steering files, were archived outside the checkout.
A verified Git bundle preserves all existing references. A preservation manifest
records hashes for all source files and 543 existing research artifacts, excluding
the model download/cache directory.

The checkpoint is at
`/home/krish/chimera-checkpoints/milestone-006-before-20261129T104222Z`.
It contains `working-source.tar.gz`, `history.bundle` and `preservation.json`.
Review these before any later source checkpoint or user-authorized publication.

No automatic commit or push is part of this workflow. Raw neural matrices, model
downloads, environments and caches remain outside the browser export.

## Architecture

The laboratory uses React, TypeScript, Vite, React Three Fiber and interactive
time-series plots. A Python exporter consumes existing 003C, 004B and 005
artifacts. Replay time drives the body, camera and neural views. Every displayed
sample is selected from actual data at or before the current simulation time.

Neural Surgery selects validated precomputed configurations and conditions.
The interface labels those comparisons REPLAY.

## Run the laboratory

Use Node 22.12 or newer. The tested Linux runtime is Node 22.23.5 with
npm 10.9.9. From the repository root, run the following commands.

```bash
cd frontend
npm ci
npm run dev
```

The development URL is `http://localhost:5173/`. For the production build,
run `npm run build` followed by `npm run preview -- --port 4173`.
The local production preview was verified from Windows at
`http://localhost:4173/` with an HTTP 200 response.

This workspace has an isolated Linux Node installation. Enable it in a
new WSL shell with the following command before invoking npm.

```bash
export PATH="$HOME/.local/share/chimera-tools/node-v22.23.5-linux-x64/bin:$PATH"
```

The packaged replay needs Node and the supplied compact assets. The Python
environments provide experiment execution, raw artifact validation and re-export.

## User-facing instrument

Embodiment replays measured CF2X positions and orientations from every 48 Hz
flight sample. The body mesh is a schematic representation. Camera controls
offer follow, orbit and overhead views. The trajectory and available collision
boxes derive from saved PyBullet state and scene metadata. Rotors are rendered
as static schematic geometry because rotor animation is absent from telemetry.

Neural Surgery opens paired measured population fields, original mean-activity
traces, intervention configuration, sham and restoration checks, and the
non-forced activity difference. The four available replay configurations are
the stationary, translating, looming and authentic drone-camera recordings from
005. Their intervention targets are the validated T4a-d clamp. T4/T5 population
selection changes the observed population. It does not execute a new clamp.

The five displayed conditions are intact, sham, intervened, restored intact and
repeated intervention. Each condition comes from a separate recorded inference.
The UI exposes model node IDs and coordinates through population-field hover.
These are computational retinotopic coordinates from Flyvis, with a shared
measured activity scale for each displayed pair. Directional preference and
anatomical 3D geometry are outside the available visualization data.

The experiment library also includes the 003C hover, 004B collision control
and visual decoy. The research findings page retains the failed 004A, 004A-R
and 004B camera gates, the successful privileged geometry oracle, and the
recorded polarity protocol discrepancy. Cross-flight comparison reports
different seeds and geometry explicitly.

The recorded embodiment inspector loads the actual 005 non-actuating probe.
It displays the latest past body sample, its age, and intact/intervened neural
signals paired with the same measured body state. The pipeline terminates in
observation and experimental comparison. The existing PID and geometry oracle
provide the recorded flight behavior.

## Export and integrity

The exporter is `chimera.backend.experiments.lab_export`. It consumes the
original 003C, 004B, 005 and earlier evaluation artifacts. The package contains
seven recordings and four research findings. The versioned schema is
`chimera.lab-export/1.0`, with per-recording
`chimera.lab-recording/1.0` records.

`frontend/public/data/manifest.json` registers 47 source artifacts and 41
packaged assets, including SHA-256 hashes and sizes. The export occupies
14,015,708 bytes including its manifest. Repeating the export into an independent
temporary directory reproduced all manifest entries exactly.

```bash
.venv/bin/python -m chimera.backend.experiments.lab_export \
  --output-dir runs/lab/data-rebuilt
.venv/bin/python -m chimera.backend.experiments.lab_export \
  --output-dir frontend/public/data --verify
```

Choose a new destination for each export. Existing destinations fail before
writing. An initial export with an inconsistent default recording ID is
preserved at `runs/lab-export-attempt-006.1`. The final exporter verifies the
default ID as well as asset integrity.

Neural mean traces retain every native 60 Hz response row and are computed
directly from the original float32 activity arrays using float64 means.
Lossless little-endian float32 spatial samples retain eight documented T4/T5
populations at 4 Hz. Camera tiles contain unmodified 96×96 source RGB pixels
sampled at 5 Hz. Original frame indices, ticks and timestamps remain attached.
These lower display rates bound package size while retaining full native
response traces for temporal propagation inspection.

The browser verifies JSON, binary and image bytes against the export manifest.
Cached assets are keyed by path and content hash. Runtime schema checks reject
incompatible recordings, malformed clocks and mismatched series lengths.
A missing camera or neural archive produces a visible unavailable state.

Each view selects the latest recorded sample at or before the cursor time.
Camera and spatial timestamps are displayed explicitly. The 60 Hz neural
traces expose the first non-forced change at 5.016667 s in the drone recording.
The 4 Hz fields provide spatial inspection. Their displayed sample age must
be considered when inspecting intervention onset.

## Tests and clean installation

The complete Python regression passed 83 physics/portable tests and 14 genuine
Flyvis tests. These preserve all 89 tests from 005 and add eight export checks.
Frontend validation passed 11 unit/component tests and seven real-browser tests,
for 115 passing tests across the four suites with zero final failures.

| Suite | Tests | Measured duration |
| --- | ---: | ---: |
| Physics and portable contracts | 83 | 24.808 s |
| Isolated pretrained Flyvis | 14 | 92.815 s |
| Frontend unit/component | 11 | 1.68 s |
| Chromium browser | 7 | 15.580 s |

The browser suite checks recorded pose/clock alignment, camera frames, all
surgery conditions, T5 selection, the measured embodiment probe, missing camera
handling, negative findings, comparison metrics, playback, pause and responsive
layout. The initial browser test failure selected a hidden dropdown option.
The corrected test verifies the visible restoration result.

```bash
env -u DISPLAY -u WAYLAND_DISPLAY PYTHONDONTWRITEBYTECODE=1 \
  .venv/bin/python -B -m unittest discover -s tests -q
PYTHONDONTWRITEBYTECODE=1 FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" \
  .venv-flyvis/bin/python -B -m unittest discover -s tests/neural -q
cd frontend
npm test
npm run build
npx playwright install chromium
npm run test:e2e
```

Export tests verify source hashes, original mean activity, lossless spatial
samples, exact sham/restoration/repeated summaries, camera pixels, preserved
motion and negative findings. In a checkout without the ignored raw archives,
source-comparison tests report explicit skips. Packaged integrity tests and
frontend tests use the included compact assets.

A separate temporary copy under
`/tmp/chimera-006-clean-eqiei89e/frontend` passed `npm ci`,
`npm run build` and `npm test`. The package lock pins all JavaScript
dependencies. The final npm audit reports zero vulnerabilities. Runtime
dependency license metadata and distributed notices are included under
`frontend/public/licenses/`.

## Browser measurements and screenshots

The reproducible browser smoke command is `node scripts/measure.mjs` from
`frontend/` while the production preview runs on port 4173. It records actual
performance entries, the embodiment probe and screenshots.

The measured Chromium version is 159.0.8154.6. SwiftShader provided the WebGL
renderer in this headless WSL check. Navigation through network idle and verified
neural/camera readiness took 1,182.606 ms. The short replay sample had a median
animation-frame interval of 33.3 ms and a 95th percentile of 50.0 ms. The reported
point-in-time JavaScript heap was 33,100,000 bytes. No page errors were observed.
These timings describe the local smoke run and do not establish neural inference
latency or hardware GPU performance.

The large static chart paths are memoized independently of the moving timeline
cursor. The 3D renderer loads as a separate lazy chunk. Production JavaScript
includes an approximately 769 KB main chunk and a 955 KB scene chunk before
compression. Vite reports its default chunk-size warning. Further bundle
optimization remains available for submission packaging.

Actual screenshots and machine-readable results are preserved in
`runs/lab/milestone-006.20261130/`. The automated browser viewport was
1440×1000, with a separate 390×844 responsive check.

## Scope and remaining work

The local laboratory gate is complete. The static build supports research replay
and comparisons with original provenance. New inference remains available through
the existing 005 Python command. Adding a live inference service would require
job handling and fresh output validation.

The findings establish internal numerical model causality under the tested
interventions. Biological behavior, reliable camera-only obstacle detection,
neural superiority and neural flight-control consequences remain unvalidated.
The earlier negative findings remain intact. Public deployment and hackathon
submission packaging remain Milestone 007 work.

New deliverables are the exporter, its regression tests, `frontend/`,
this guide and the compact export. README, THIRD_PARTY, the ignore list and
Kiro task/specification addenda describe the integrated laboratory. Original
simulation, stabilization, neural inference and surgery implementations are
preserved by content hash against the external checkpoint.
