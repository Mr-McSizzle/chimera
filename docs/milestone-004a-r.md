# Milestone 004A-R | Spatial neural readout investigation

## Audit

The original 004A report and replay were checked in place. The selected
pooled T5 readout detected 0/8 held-out looming trials with 0/40 false
positives. Image change detected 0/8 with 3/40 false positives, and image
expansion detected 8/8 with 0/40 false positives. The held-out replay's
source checksums, frame clock, scores and flags matched. The original
calibration, evaluation and diagnostic JSON hashes are recorded in the
new evaluation.

The pooled features took absolute one-frame activity changes, then
aggregated across nodes. That discarded response sign, node position,
and T4/T5 subtype direction. Opposite vectors and distinct spatial
arrangements could produce the same pooled score. The original
stationary trials also showed a large transient after the change from
gray initialization to the patterned baseline.

Flyvis exposes documented upstream subtype labels and axial retinal
coordinates. This study joins each of the eight T4/T5 subtypes to the
721 input sites by coordinate, verifying each site appears exactly
once per subtype. The published T4/T5 motion results motivate the
directional probes. The preferred directions used here are measured
from this checkpoint and this raster convention. [Flyvis connectome tutorial](https://turagalab.github.io/flyvis/examples/01_flyvision_connectome/)
· [Moving-edge tutorial](https://turagalab.github.io/flyvis/examples/04_flyvision_moving_edge_responses/)
· [Published model description](https://pmc.ncbi.nlm.nih.gov/articles/PMC11525180/)

## Registered experiment

The [protocol](milestone-004a-r-protocol.json) was written before any
004A-R inference. SHA-256
`5fe273ded61d551cdd35a9b390d2cc93fd576a7bb36443374a4e03ce655577a5`.
Four seeds generate 28 calibration trials and eight disjoint seeds
generate 56 held-out trials. The held-out stimuli are generated only
after the calibration file is frozen. Each group has looming,
translation, recession, contrast ramp, brightness ramp, background
motion and stationary conditions.

Each trial uses a synthetic, 96×96 grayscale image plane with a seeded
sinusoidal background. The renderer provenance explicitly identifies the
synthetic raster. The stimulus keeps the existing RGB8 archive and
60 Hz clock, with 84 frames (1.4 simulated s) and 36 common baseline
frames (0.6 s). The first potentially changed image is frame index 36
at 0.6167 s. Ramp durations alternate between 21–26 and 30–36 frames.
Each seed determines center, initial radius, radius gain, contrast
magnitude and background texture. The protocol text groups polarity
with the seeded draws. The implementation instead assigns it by the
fixed group index to balance both polarities within each split.

The disk is an additive contrast mask on the texture. Translation is
matched to ideal outward edge displacement. The stationary contrast
control matches the ideal area-integrated absolute contrast by using
the square of the radius gain. The brightness ramp shifts foreground
and background together. The background-motion control shifts the
texture behind a stationary disk. Raster quantization limits exact area
matching.

The 003C conversion uses the same planar hex lattice, nearest-pixel
sampling and normalized Rec.709 luma. Flyvis starts from its one-second
gray initialization. The late patterned baseline is frames 24–35.
No feature uses the known stimulus center, polarity, condition or
trajectory during scoring.

## Directional and spatial features

Sixteen independent moving-edge probes use eight directions and two
polarities. For each subtype, use the matching contrast polarity, then
measure the mean positive deviation in the central retinal sites.
Subtract the minimum directional response, and compute its circular
resultant. The unit resultant supplies the direction vector. The
largest measured response supplies the subtype scale. The resultant
strength and absolute scale are both retained because they describe
different properties of the probe response.

For the disk stimuli, take the positive activity deviation at each
subtype and site from the late patterned baseline, divided by that
subtype's probe scale. Sum these as activity mass and combine them
with the direction vectors to obtain a vector at each site. The
activity-weighted site centroid supplies a framewise reference point.

| Candidate | Definition and rationale |
|---|---|
| Radial coherence | Sum the vector projections along the outward unit radii, then divide by total activity mass. Opposing radial signs distinguish outward from inward structure. |
| Outward moment | Mean of the vector dot product with each site's displacement from the centroid. Preserves the strength and spatial reach of the outward pattern. |
| Spread growth | Change in the activity-weighted RMS radius over three frames. Tests whether the active region grows, independently of the direction estimate. |

The classical image-expansion baseline is the 004A fraction of pixels
with absolute luma deviation greater than 0.04 from the current image
median. All scores are centered by their own late-baseline mean. Confirm
a detection on the third consecutive frame at or above threshold.
Calibration sets the lowest cutoff permitting at most 10% false positives.
Select the neural feature by calibration detections, then fewer false
positives, then registered feature order. The held-out gate requires
at least 6/8 detections and at most 4/48 false positives.

## Reproduce

From the repository root, use the existing Flyvis environment. The
synthetic stimulus generator and score logic also work in the physics
environment with NumPy.

```bash
run_dir=$(mktemp -d "$PWD/runs/neural/milestone-004ar.XXXXXX")
FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" \
  .venv-flyvis/bin/python -m chimera.neural.readout_recovery \
  --output-dir "$run_dir/results" --prior runs/neural/milestone-004a.gIA7HD
```

The command writes `protocol.json`, `direction-probes.json`,
`calibration.json`, `evaluation.json` and the diagnostic PNGs.
Each trial keeps its synthetic RGB archive and compact T4/T5 response
NPZ, with timestamps, original lattice, feature order, full-activity
digest, and source stimulus checksum. The original 004A results are
read for diagnostics. The fresh calibration plots use the first
calibration seed, and the replay uses the first held-out looming seed.

## Observed results and recommendation

**FAIL.** Calibration selected outward moment with 1/4 detections and
2/24 false positives. The held-out result was 3/8 detections and 7/48
false positives, below the detection minimum and above the false-positive
maximum.

| Frozen feature | Held-out looming detected | Held-out false positives | Median confirmation latency |
|---|---:|---:|---:|
| Radial coherence | 0/8 | 5/48 | — |
| Outward moment | 3/8 | 7/48 | 0.3167 simulated s |
| Spread growth | 3/8 | 16/48 | 0.3167 simulated s |
| Image expansion | 8/8 | 10/48 | 0.0417 simulated s |

Six of the seven outward-moment false positives were brightness ramps
and one was a contrast ramp. The image baseline's false positives
included four translations, three contrast ramps, and three background
motions. Its perfect detection on the new positives came with a
20.8% false-positive rate, above the benchmark limit. The held-out
outward-moment detection rate was 37.5%, with a descriptive 95% Wilson
interval of 13.7–69.4%. At least one false positive occurred in six
of eight seeded groups, with a descriptive interval of 40.9–92.9%
for that group-level rate. The six controls in a group are matched
and correlated. These intervals illustrate sample size uncertainty
within the seeded scene family.

The original and fresh calibration spatial plots show T4/T5 activity
at retinal sites and probe-weighted direction vectors at a fixed
post-onset time. The fresh calibration time courses show the common
pre-onset transient, then the condition-specific scores. These plots
use calibration data only.

The direction probes measured a T4d peak response of 0.000375 model
units, compared with a median subtype peak of 0.0691. Dividing by the
small T4d scale gave that subtype a median 94.7% share of post-onset
activity mass in calibration. An exploratory calibration-only check
floored subtype scales at one quarter of the median probe scale,
recomputed outward moment, and recalibrated under the same
false-positive cap. Detections fell from 1/4 to 0/4 at 2/24 false
positives. The held-out run used the registered scales throughout.

For the calibration stationary trials, the median mean absolute
one-frame T4/T5 change fell from 0.0260 over the first 12 images to
0.000177 over the final 12 baseline images. The longer patterned
prelude reduced that transient, while the registered directional
normalization remained sensitive to small probe responses. The
archived RGB values ranged from 30 to 219, the first 36 frames matched
within every group, and all 84 response archives matched their
stimulus digests and clocks.

Replay of held-out seed 49101's looming trial matched the full model
activity digest, T4/T5 activity array, feature traces, and frozen
detector flags exactly. Median CPU inference was 1.767 s per
1.4 simulated s, with a 1.424–2.383 s range. The 16 direction probes
took 24.944 s of inference. The command took 198.23 s and peaked at
1,301,060 KiB RSS on the pinned single-thread WSL2 setup.

Retain Flyvis as an experimental observation subsystem. Conventional
visual sensing should carry the safety role in future simulation-only
navigation experiments, with its own validation against texture,
ego-motion and lighting changes. The simple area baseline is a useful
comparator for that work. These results concern one pretrained
checkpoint and one synthetic scene family. They establish neither
biological looming selectivity nor a validated obstacle detector.

The physics suite passed 64 tests in 16.485 s. The Flyvis suite passed
7 tests in 82.536 s, for 71 passing tests including all 67 prior tests.
