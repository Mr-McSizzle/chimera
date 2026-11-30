# Devpost project draft

Draft only. The owner must publish the implementation, verify the application
and upload the video before replacing the pending fields and submitting.

**Project:** CHIMERA  
**Category:** Frankenstein  
**Tagline:** A reproducible laboratory for biological visual computation in
artificial embodiment.

**Application URL:** pending owner deployment and public verification  
**Source:** https://github.com/Mr-McSizzle/chimera  
**Implementation release commit:** pending owner review, commit and push  
**Public YouTube demo:** pending recording and upload

## Inspiration

What changes when a visual computation shaped for one organism receives
sensory input from a different body? CHIMERA makes that question experimental:
a simulated quadcopter supplies recorded camera observations to a genuine
pretrained fruit-fly visual model, and a browser laboratory makes the
resulting measurements inspectable.

## What it does

Explore actual 3D physics trajectories, synchronized camera frames and neural
activity. Compare intact, sham, intervened, restored and repeated conditions.
Inspect documented T4/T5 populations and spatial coordinates. Follow compact
assets back to checksum-linked original observations.

The Neural Surgery experiment clamps selected internal recurrent activity
states. This changes subsequent model computation, rather than editing a
plotted response. The browser displays already computed comparisons; it does
not execute live inference or control flight.

## How we built it

The research engine uses Python 3.12, PyBullet and the pinned
gym-pybullet-drones physics and PID stabilization. A separate environment runs
Flyvis 1.2.0 with the official checkpoint and deterministic CPU inference.
Typed artifacts preserve model hashes, camera indices, physics ticks and
simulation timestamps.

The laboratory uses React, TypeScript, Three.js, React Three Fiber and
Recharts. A verified static dataset makes public exploration possible without
downloading weights or running Python. The source includes tests, protocols,
dependency locks, upstream notices and reproduction commands.

## What is original

CHIMERA joins real physics-camera recordings, provenance-preserving neural
observations, controlled recurrent-state interventions and an interactive
embodiment comparison instrument. The original contribution is this
experimental system and its measured studies. PyBullet, Flyvis, pretrained
parameters and their biological constraints are upstream contributions.

## Results and limitations

All four paired inputs showed exact sham, restored-intact and repeated-
intervention comparisons on the tested installation. Non-forced model states
first changed one integration update after clamping began. This supports
computational causality within the model.

The earlier obstacle-detector studies failed. The recovery neural readout
detected 3/8 looming trials with 7/48 false positives. Classical expansion
detected 8/8 with 10/48 false positives. The 004B camera-depth evaluation had
one false alarm among five negative trials and failed its gate. Its privileged
geometry reference completed eight held-out flights without obstacle contacts.

These small experiments do not validate biological behavior, neural flight
control, camera-only safety or superiority over conventional sensing.
The system is simulation-only. Full neural inference is offline and its
wall-clock costs are documented. Flyvis models a visual circuit, not a
complete fly brain.

## Kiro contribution

Kiro produced the initial requirements, design, task and steering documents,
experiment scaffolding, scenario/controller interfaces, telemetry and runner,
and original mock-based tests. The root .kiro directory and
IMPLEMENTATION_REPORT.md preserve that work. Later real-physics integration,
Flyvis pipelines, safety studies, Neural Surgery and the browser instrument
were extended by Codex.

The owner reported Kiro CLI network failures during later development.
We retain genuine artifacts rather than inventing sessions or attributing
later milestones to Kiro. See docs/kiro-contributions.md for file-level
evidence and the limits of historical authorship evidence.

## Challenges and next steps

Matching independent physics, controller and camera clocks required explicit
timestamp contracts. Failed detector gates exposed nuisance sensitivity and
missed events, so those readouts remain observations. The intervention adapter
also required inspecting the pinned recurrent-state update API.

Future work could test additional biological substrates and embodiments,
independently validated readouts, and carefully measured closed-loop
experiments. Those directions are not implemented capabilities.

## Links to include with the final submission

- Public application and a tested fragment route to Neural Surgery.
- Public repository containing the actual implementation and root .kiro.
- Public YouTube demo under three minutes.
- README, reproducibility guide, technical overview and third-party attribution.
- Milestone reports retaining the original negative findings.
