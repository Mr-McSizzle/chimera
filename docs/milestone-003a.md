# Milestone 003A | Flyvis visual inference

The benchmark uses the official pretrained Flyvis 1.2.0 network
`flow/0000/000`, the model in Turaga Lab's custom stimuli tutorial.
The run uses a single CPU thread and PyTorch deterministic algorithms.
The tested platform is x86-64 WSL2 Ubuntu 24.04 with Python 3.12.3.
[Flyvis install guide](https://github.com/TuragaLab/flyvis/blob/v1.2.0/docs/docs/install.md)
· [Custom stimuli tutorial](https://turagalab.github.io/flyvis/examples/07_flyvision_providing_custom_stimuli/)

## Install and run

From the CHIMERA repository root, create a virtual environment dedicated to
Flyvis. The lock records the tested dependency versions, including the CPU
builds of PyTorch and torchvision. Flyvis 1.2.0 declares Python
`>=3.9,<3.13`. Its optional `pretrained` extra pins Numba 0.55.2, which
predates Python 3.12 support. Inference uses the base package and the
separately downloaded weights.

```bash
python3.12 -m venv .venv-flyvis
.venv-flyvis/bin/python -m pip install --no-deps \
  --index-url https://download.pytorch.org/whl/cpu \
  'torch==2.6.0+cpu' 'torchvision==0.21.0+cpu'
.venv-flyvis/bin/python -m pip install -r requirements-flyvis.txt
.venv-flyvis/bin/python -m pip check

export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"
.venv-flyvis/bin/flyvis download-pretrained
.venv-flyvis/bin/python -m chimera.neural.experiment
.venv-flyvis/bin/python -m chimera.neural.experiment --output-dir runs/neural/milestone-003a-repeat
.venv-flyvis/bin/python -m unittest discover -s tests/neural -v
.venv/bin/python -m unittest discover -s tests -v
```

The download uses Turaga Lab's public Google Drive archive. The API verifies
the archive against the upstream SHA-256 and checks the selected checkpoint,
model configuration, and bundled connectome against their recorded digests.
It loads the checkpoint's network parameters strictly with PyTorch's
weights-only loader. After download, the benchmark runs locally. Flyvis may
compile and cache the connectome on the first model load.
[Upstream downloader and checksums](https://github.com/TuragaLab/flyvis/blob/v1.2.0/flyvis_cli/download_pretrained_models.py)

## API and artifacts

API version `1.0` is available in `chimera.neural.inference`. Construct
`FlyvisInference(data_dir)`, then call
`model.predict(luminance, dt_s=0.01)`. Supply a nonempty
`(frames, 721)` array of normalized grayscale values in `model.input_uv`
order. The timestep must be positive and at most 20 ms. Each call advances
the model through one second of gray adaptation before processing the
input frames. The returned float32 array has shape `(frames, 45669)`.
Row `i` is the state at the end of input frame `i`. Use each model
instance serially because Flyvis reuses the stimulus buffer. A future
caller can sample rendered frames into this same input coordinate order.

The stationary, translating, and expanding dark disks share their first
frame, contrast, and background. Each sequence has 40 frames at 10 ms
intervals. The expanding disk has a fixed center and a linearly increasing
radius in the plane of the hex lattice. The disk represents an expansion
stimulus with no physical distance or time-to-collision calibration.

Each run saves `report.json` and `responses.npz`. The report contains
the exact model identifiers, checkpoint provenance, shape and dtype of
each response, and elapsed wall time per stimulus including adaptation.
Model loading is timed separately. The NPZ contains the luminance
inputs, all raw responses, sample times, input coordinates, and upstream
node index, type, role, and hex coordinates. Its SHA-256 is in the
report. It can be read with `np.load(path, allow_pickle=False)`.

Compare the full arrays from independent runs on the same installation.

```bash
.venv-flyvis/bin/python - <<'PY'
import numpy as np

with (
    np.load("runs/neural/milestone-003a/responses.npz", allow_pickle=False) as first,
    np.load("runs/neural/milestone-003a-repeat/responses.npz", allow_pickle=False) as repeat,
):
    assert set(first.files) == set(repeat.files)
    for name in first.files:
        np.testing.assert_array_equal(first[name], repeat[name])
print("All arrays match exactly.")
PY
```

## Biological scope

Flyvis models motion pathways in the fly optic lobe, spanning the retina,
lamina, medulla, lobula, and lobula plate. The installed graph contains
45,669 nodes across 65 model type labels and 1,513,231 edges. The input
replicates each spatial luminance sample across the eight modeled
photoreceptor types R1 through R8. Output columns use upstream labels,
including L1, Mi1, T4a through T4d, and T5a through T5d. The NPZ preserves
the full label mapping. The exported values are Flyvis's continuous node
activity state, which drives synaptic transmission through rectification
in the upstream dynamics. The checkpoint also contains an optical flow
decoder. This API exposes node activity only. [Flyvis connectome tutorial](https://turagalab.github.io/flyvis/examples/01_flyvision_connectome/)
· [Model paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC11525180/)

The pairwise response RMSE measures numerical differences across all
nodes and frames for these particular inputs. It provides a check that
the model responds differently to the three stimuli. Claims about looming
selectivity or agreement with biological recordings would require separate
validation. Exact replay was tested on one pinned CPU
installation. Other hardware and software builds may differ.
