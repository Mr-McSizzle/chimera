# Milestone 004A | Neural readout discovery

The study compares four Flyvis activity features with two image baselines
on controlled PyBullet visual stimuli. It uses the existing camera clock,
image conversion, pretrained model and 003C observation schema.
The result is an offline detection trace and a benchmark of its
performance on held-out scenes.

## Trial design

Four matched groups are reserved for calibration and eight for held-out
evaluation. Each group contains six deterministic trials with 48 frames
at 60 Hz. Every condition in a group shares the first 12 images. The
first changed stimulus frame is frame index 12 at 0.2167 s. The camera
archives record the group, geometry, timing, contrast and polarity.
Offsets, gains, ramp durations, contrast and backgrounds differ between
the two splits. The groups are fixed in
`chimera/vision/readout_fixtures.py`.

| Condition | Change after the shared baseline |
|---|---|
| Looming | The disk approaches along a fixed view ray, with apparent radius increasing linearly in the ideal pinhole projection |
| Translation | The disk moves at constant depth, with displacement matched to the ideal outward edge displacement of the looming disk |
| Receding | The disk moves away along the same view ray, reducing apparent size |
| Contrast | A stationary disk changes contrast by the square of the looming radius gain, matching the ideal area-integrated absolute contrast |
| Brightness | The disk and background undergo the same additive brightness ramp, preserving disk contrast |
| Stationary | Disk and background stay fixed, exposing model drift after gray adaptation |

The matching is geometric. Rasterization and finite disk thickness can
introduce small differences in measured area and contrast. The fixed
camera, simple geometry and independent trials make the operating point
easy to reproduce on the tested build. The test set samples eight
parameter combinations from this scene family.

## Readout and calibration

The pretrained checkpoint is `flow/0000/000` from Flyvis 1.2.0. T4 and
T5 are documented directional motion populations in the fly optic lobe.
Here the four upstream subtypes in each family are pooled. The pooling
discards direction and computes a descriptive model feature.
[Flyvis moving-edge documentation](https://turagalab.github.io/flyvis/examples/04_flyvision_moving_edge_responses/)
· [Model paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC11525180/)

The four neural candidates use one-frame absolute activity differences.
They are the mean across T4, the mean across T5, the mean across all
model nodes, and the fraction of T4/T5 nodes whose change exceeds 0.01
model units. The latter cutoff is fixed by the feature definition. The
image baselines are mean absolute frame difference in normalized luma
and the fraction of pixels more than 0.04 luma units from the current
frame median. The area baseline exploits the isolated disk and flat
background in this dataset.

For each trace, subtract its mean over the first 12 frames. Divide by
the median absolute sustained peak among calibration negatives, with a
scale floor of `1e-6`. A sustained peak is the maximum of the minimum
scores in each three-frame window after the baseline. A detection is
confirmed on the third consecutive frame at or above threshold. Latency
is measured from stimulus onset to that confirmation in simulation
seconds. Reported latency covers detected positives.

For each candidate, choose the threshold that maximizes calibration
detection subject to at most 10% calibration false positives. Ties favor
lower false-positive rates and then higher thresholds. Choose the
neural feature using calibration detection and false-positive rates,
with fixed feature order for ties. Freeze all thresholds before running
held-out inference. The predeclared held-out gate is at least 75%
detection and at most 10% false positives. This is a benchmark criterion
for these fixtures.

## Reproduce and load artifacts

Run from the CHIMERA root using the existing two environments.

```bash
study_dir=$(mktemp -d "$PWD/runs/neural/milestone-004a.XXXXXX")
.venv/bin/python -m chimera.vision.readout_fixtures --output-dir "$study_dir/camera"
export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"
.venv-flyvis/bin/python -m chimera.neural.readout_experiment \
  --fixtures "$study_dir/camera" --output-dir "$study_dir"
```

Optionally append `--experiment <003C report.json> --camera <source-camera.npz>`
to produce a readout for a saved flight. This trace is unlabelled and
excluded from calibration and evaluation. The supplied camera must match
the linked observation's SHA-256 and frame clock.

`calibration.json` records the thresholds, scales, source camera digests
and model provenance. `evaluation.json` records split metrics and
per-trial decisions, times, baseline variability and peaks. Full
`chimera.neural-observation/1.0` archives are saved in `observations/`.
Held-out traces use `chimera.neural-readout/1.0` NPZ files with
`physics_tick`, `simulation_time_s`, `score`, `detected` and
`metadata_json`. Metadata identifies the frozen detector and calibration
hash and links to its original neural archive by relative path and
SHA-256. The loader and source verification use only NumPy.

```python
from pathlib import Path
from chimera.neural.readout import NeuralReadout

path = Path("runs/neural/<study>/readouts/h01-looming.npz")
readout = NeuralReadout.load(path)
readout.verify_source(path)
```

## Observed results

The calibration rule selected `t5_change`. Its scale was
`0.010811923305785362` and its normalized threshold was
`-0.2050602715024471`. It detected two of four calibration positives at
two false positives among 20 controls. It missed all eight held-out
looming trials and failed the held-out gate.

| Feature | Calibration TP / 4 | Calibration FP / 20 | Held-out TP / 8 | Held-out FP / 40 | Held-out median confirmation latency |
|---|---:|---:|---:|---:|---:|
| T4 change | 1 | 2 | 0 | 0 | — |
| T5 change | 2 | 2 | 0 | 0 | — |
| All-node change | 2 | 2 | 0 | 3 | — |
| T4/T5 recruitment | 2 | 2 | 0 | 0 | — |
| Image change | 0 | 0 | 0 | 3 | — |
| Image expansion | 4 | 0 | 8 | 0 | 0.2083 s |

The all-node and image-change false positives were all brightness ramps.
The held-out T5 looming sustained peaks ranged from −4.606 to −0.886,
below the frozen threshold. They exceeded their matched brightness
controls in 0 of 8 groups and their matched stationary controls in 3
of 8. Across held-out stationary trials the median within-trial T5 score
standard deviation was 2.109 during the shared baseline and 0.000684 over
the final eight frames. This drift under a fixed image is consistent with
a transition from the gray initialization to the patterned baseline.
An exploratory calibration-only check replaced the 12-frame centering
mean with the mean of frames 8–11 and recalibrated T5. Detections fell
from 2 to 1 at the same two false positives. The original held-out
analysis retained its frozen settings.

All 12 groups had pixel-identical baseline frames across conditions.
At the endpoint, the contrast control's area-integrated absolute
contrast was 95.7–101.2% of its matched looming stimulus. Reprocessing
`h01-looming` reproduced the full neural activity and readout scores and
flags exactly. The same artifact reader verified the source hashes and
clocks for the held-out replay and the 840-frame unlabelled hover.

The geometric image-area baseline is the positive result for this
scene family. Its use on textured backgrounds or moving cameras would
need separate evaluation. The pooled activity results give no evidence
for a reliable expansion detector under this design. A future neural
comparison could preserve retinotopic locations and test outward flow
against translation and contrast changes, with a longer patterned
adaptation period and fresh held-out scenes. The data characterize
simulated model activity from one checkpoint.

On the pinned single-thread WSL2 CPU installation, the 72 trials took a
median 1.325 s of Flyvis inference each, including gray adaptation.
The measured range was 1.083–1.872 s. Total inference across the 72 trials
was 96.448 s, excluding the replay and model initialization. The evaluation
process peaked at 1,247,024 KiB RSS. Each simulated trial spans 0.8 s.

```bash
.venv/bin/python -m unittest discover -s tests -v
FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" \
  .venv-flyvis/bin/python -m unittest discover -s tests/neural -v
```

The final suites passed 60 physics-environment tests in 14.367 s and
7 Flyvis-environment tests in 68.558 s. This includes all 62 prior tests.
