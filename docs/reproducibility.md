# Reproduce CHIMERA

## Public laboratory

The browser replays included, authentic observations. It does not execute
Flyvis, modify weights or recompute a flight when a condition is selected.
Use the public application after owner publication, or use this local path:

```bash
cd frontend
npm ci
npm run build
npm run preview -- --port 4173
```

Node 22.23.5 / npm 10.9.9 was tested. Node 22.12+ is required.
The build verifies the compact dataset before bundling. It needs no Python,
model files, external fonts, cloud backend or authenticated inference service.

```bash
npm test
npx playwright install chromium
npm run test:e2e
```

Playwright may require Linux system libraries. Install those using the official
Playwright system-dependency instructions for your distribution. The tests run
Chromium against the built site with its production security headers on port
4174. Stop another service on that port before testing.

## Isolated research environments

The tested research platform is x86-64 WSL2 Ubuntu 24.04, Python 3.12.3.
Run from the repository root. Creating these environments requires downloads
and adequate free disk space. A cached PyBullet wheel makes subsequent
installations faster; a cold install can compile C++.

```bash
sudo apt-get update
sudo apt-get install -y build-essential git python3.12-dev python3.12-venv libgl1 libx11-6
python3.12 -m venv .venv
.venv/bin/python -m pip install pip==24.0 setuptools==80.9.0 wheel==0.45.1 poetry-core==2.2.1
.venv/bin/python -m pip install --no-deps --no-build-isolation -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

The explicit physics runtime is intentionally smaller than the upstream training
suite. Upstream package metadata still requests training, plotting and recording
packages, and setuptools >=84.1. This runtime uses setuptools 80.9.0.
Consequently physics `pip check` reports those documented omissions. Tests
exercise the actual runtime imports and real headless PyBullet simulations.
They do not certify the omitted upstream training tools.

Create the separate neural environment. Do not combine the two locks.

```bash
python3.12 -m venv .venv-flyvis
.venv-flyvis/bin/python -m pip install --no-deps \
  --index-url https://download.pytorch.org/whl/cpu \
  'torch==2.6.0+cpu' 'torchvision==0.21.0+cpu'
.venv-flyvis/bin/python -m pip install -r requirements-flyvis.txt
.venv-flyvis/bin/python -m pip check
export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"
.venv-flyvis/bin/flyvis download-pretrained
.venv-flyvis/bin/python -m unittest discover -s tests/neural -v
```

Flyvis 1.2.0 supports Python below 3.13. Its optional pretrained extra has an
obsolete Numba pin; the tested setup uses the base package and official downloader.
The archive, checkpoint, connectome and configuration are verified in
`chimera/neural/inference.py`. The checkpoint is `flow/0000/000`,
`chkpts/chkpt_00000`, SHA-256
`d0e42857e738d0315897c2d50fde9eb3fb1a3fb1f071d55dfc13d53d72bccc3f`.
Download availability and upstream weight terms are external dependencies.
Weights are excluded from the source and website packages.
See [003A](milestone-003a.md) for the official downloader and provenance links.

## Regenerate experiments and the portable laboratory

Use fresh output directories. These commands execute actual physics and
pretrained inference. Historical raw archives are intentionally ignored by Git;
their absence in a new checkout is expected.

```bash
export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"

.venv/bin/python -m chimera.vision.fixtures \
  --output-dir runs/reproduction/fixtures
.venv/bin/python -m chimera.backend.experiments.cli \
  --scenario hover_test --controller pid --seed 42 \
  --output runs/reproduction/hover/flight.json \
  --camera-output runs/reproduction/hover/camera.npz
.venv-flyvis/bin/python -m chimera.neural.camera \
  runs/reproduction/hover/camera.npz \
  --output runs/reproduction/hover/activity.npz \
  --experiment runs/reproduction/hover/flight.json

.venv/bin/python -m chimera.backend.experiments.safety_validation \
  --output-dir runs/reproduction/safety
.venv-flyvis/bin/python -m chimera.backend.experiments.surgery_experiment \
  --camera runs/reproduction/safety/held-out/solid_dim/camera.npz \
  --experiment runs/reproduction/safety/held-out/solid_dim/flight.json \
  --fixtures runs/reproduction/fixtures \
  --output-dir runs/reproduction/surgery

.venv/bin/python -m chimera.vision.readout_fixtures \
  --output-dir runs/reproduction/readout-fixtures
.venv-flyvis/bin/python -m chimera.neural.readout_experiment \
  --fixtures runs/reproduction/readout-fixtures \
  --output-dir runs/reproduction/readout
.venv-flyvis/bin/python -m chimera.neural.readout_recovery \
  --prior runs/reproduction/readout \
  --output-dir runs/reproduction/recovery

.venv/bin/python -m chimera.backend.experiments.lab_export \
  --sources-json configs/lab-sources.example.json \
  --output-dir runs/reproduction/public-data
```

Inspect the CLI help and [004B](milestone-004b.md), [005](milestone-005.md),
[006](milestone-006.md) and original protocols before interpretation.
A failed scientific gate is a valid recorded result. It is retained in the
export. The recovery report preserves its original protocol discrepancy.

The sources JSON makes the export independent of the original workstation's
run-folder names. The exporter requires sources within the project tree and
checks source references. To publish a new dataset, first preserve the included
`frontend/public/data`, review the regenerated results, and copy the complete
new export into that directory. Then rebuild and verify the site.
Do not mix an old manifest with new arrays.

The included dataset can be verified without inference:

```bash
cd frontend
npm run verify:data
```

The manifest records 41 public assets and 47 original source references.
Public asset hashes are verifiable from the included files. Original source
hashes require the corresponding raw archives. Fresh runs preserve model and
clock contracts, but wall times, paths, archive metadata and experiment IDs
can differ. Exact neural equality was measured on the pinned CPU installation;
it is not promised across all hardware and software builds.

## Resources and scientific interpretation

Physics uses 240 Hz updates, PID commands 48 Hz, and camera/neural samples 60 Hz.
Camera sample time is 1/60 s, inside Flyvis's maximum supported 20 ms update.
No controller-frame interpolation is used. Missing frames or incompatible timing
raise errors. Neural arrays retain original frame order, physics ticks and times.

The original 005 study took 114.12 external seconds and about 2.08 GiB peak RSS,
including four inputs and five paired conditions. Its full output occupied
852,343,750 bytes. Timings describe that CPU run and do not establish real-time
operation. Model download/cache and other studies need additional space.
The compact browser data is approximately 14 MB.

003C and 005 artifact readers verify referenced checksums. Browser traces use
native 60 Hz summaries; camera atlas tiles display at 5 Hz and spatial fields
at 4 Hz. Original source frame indices remain explicit. The 3D model is
schematic geometry positioned by recorded telemetry.

A clean checkout can run the portable and actual physics tests. Three tests
that inspect original ignored archives explicitly skip when those archives
are absent. The original research checkout runs those checks as well.
See [007 verification](milestone-007.md) for actual run counts and limitations.
