# Milestone 003B | Virtual camera observations

CHIMERA can capture RGB frames from a body-mounted camera in a headless
PyBullet experiment and pass them to the separate Flyvis environment.
The flight runner retains its existing kinematic observation and control
interfaces. Camera capture is enabled by `--camera-output`.

## Sampling policy

The camera samples every fourth physics tick at the default 240 Hz physics
rate. This yields 60 Hz and a 16.67 ms timestep, within the 20 ms limit of
Flyvis v1. The controller still runs every fifth physics tick at 48 Hz.
Camera timestamps derive from completed physics steps, with the first frame
at tick 4 and no frame at reset. The archive contains the actual frames
from those ticks and needs no temporal resampling.

The camera rate must divide the physics rate and be at least 50 Hz.
The CLI uses 60 Hz. Python callers may pass a different compatible
`CameraConfig` to `PyBulletSimulation`. An opt-in CtrlAviary subclass
observes completed substeps and delegates all motor forces and stepping to
upstream CtrlAviary. Captures read the pose and call TinyRenderer. Camera
configuration adds no objects to flight scenes. A seeded regression test
compares the complete telemetry with capture on and off.

## Camera schema

A compressed NPZ archive with schema `chimera.camera/1.0` stores these
arrays. Load it with `CameraSequence.load(path)` or NumPy with
`allow_pickle=False`.

| Key | Format |
|---|---|
| `metadata_json` | JSON scalar string with schema, resolution, RGB8 format, perspective calibration, coordinate conventions, rates, renderer settings, package versions, platform, and source provenance |
| `rgb` | `uint8[T,H,W,3]` in RGB channel order, top-left origin, rows down and columns right |
| `physics_tick` | Integer `[T]` of completed physics steps |
| `simulation_time_s` | `float64[T]`, computed as physics tick divided by physics Hz |
| `camera_world_xyz_m` | `float64[T,3]`, world position in meters |
| `camera_world_orientation_xyzw` | `float64[T,4]`, camera-to-world unit quaternion |

The right-handed PyBullet world uses +Z up. The camera looks along its
local +X, with +Y left and +Z up. It uses the drone's body orientation
and a body-space offset of `(0.07, 0, 0.02)` m. Defaults are 96×96,
60° vertical field of view, and clipping planes at 0.02 and 20 m.
The flight archive records the experiment ID, controller, scenario,
seed, control rate, drone model and camera mount. Fixture archives
record the procedural disk trajectory and renderer configuration.

## Flyvis handoff

In the Flyvis environment, load the archive and call
`sequence.to_flyvis_luminance(model.input_uv)`. It preserves the model's
supplied axial coordinate order and uses Flyvis's default planar hex
coordinate convention. The lattice is centered and scaled isotropically
to fit the central square of the image. The converter samples the nearest
pixel and computes normalized luma from encoded RGB using Rec.709 weights.
This is a planar sampling approximation, without calibrated optics or
photoreceptor integration.

The result is a `float32[T,721]` array in `[0,1]`. Pass it to
`model.predict(luminance, dt_s=sequence.dt_s)`. Flyvis performs gray
adaptation before the sequence, then integrates one interval per frame.
With the first capture at one interval, each response row corresponds
to the archived simulation timestamp at the same index. The offline
consumer writes luminance, raw activity, node labels, timestamps and
the input archive hash.

## Reproduce

Use the two existing Python environments from the root of the repository.

```bash
.venv/bin/python -m chimera.vision.fixtures
.venv/bin/python -m chimera.backend.experiments.cli \
  --config configs/milestone-002-hover.json \
  --output runs/vision/milestone-003b/hover-telemetry.json \
  --camera-output runs/vision/milestone-003b/hover-camera.npz

export FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data"
for name in stationary moving looming; do
  .venv-flyvis/bin/python -m chimera.neural.camera \
    "runs/vision/milestone-003b/$name.npz" \
    --output "runs/vision/milestone-003b/$name-flyvis.npz"
done

.venv/bin/python -m unittest discover -s tests -v
.venv-flyvis/bin/python -m unittest discover -s tests/neural -v
```

The three fixture scenes use real TinyRenderer output from a fixed camera.
They share the same initial disk pose. A visual-only disk either stays
still, translates laterally, or moves closer along a ray to expand in
the image. Each fixture has 40 frames at 60 Hz. The tests check that the
static image stays constant, the translated disk moves across the raster,
and the closer disk covers more pixels.

TinyRenderer runs on the CPU in PyBullet DIRECT mode. On the tested
x86-64 WSL2 installation, the small fixture scenes took about 2 ms
of renderer wall time per frame and the 96×96 hover capture took about
4 ms per frame. Those timings exclude simulation and archive writes.
The recorder holds frames in memory until export. Replay was checked
on the pinned local PyBullet build. Pixel equality across renderers or
platforms remains unverified.
