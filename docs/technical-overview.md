# Biological computation and artificial embodiment

## Research question

CHIMERA asks how a connectivity-constrained visual model responds to sensory
observations from an artificial body, and how an intervention changes its
subsequent computation. The implemented embodiment is a virtual CF2X quadcopter.
The implemented biological substrate is one pretrained Flyvis visual network.

Flyvis supplies a numerical visual-system model informed by fly connectivity.
The selected checkpoint has 45,669 nodes, 65 type labels and 1,513,231 modeled
edges. The exported state is continuous model activity. The model's original
training task is optic flow. Upstream node labels and axial coordinates are
preserved.

[Upstream implementation and paper](https://github.com/TuragaLab/flyvis)

## Sensory embodiment

Kiro's experiment interfaces connect the existing Crazyflie dynamics and PID
controller to deterministic scenarios. Physics runs at 240 Hz. Stabilization
runs at 48 Hz. A body-mounted virtual camera samples completed physics ticks
at 60 Hz, giving 16.67 ms intervals acceptable to the inference API.

The camera saves actual TinyRenderer RGB images, poses, ticks and calibration.
The converter samples 721 input positions using documented planar hex
coordinates and normalized Rec.709 luminance. This is a planar sensory
approximation. Its optical and photoreceptor properties have not been calibrated
against a living fly.

Simulation time indexes the camera and neural observations. Wall-clock model
computation remains separate. Versioned NPZ archives retain full activity and
model identities. Experiment reports reference those archives by relative path
and SHA-256.

## Intervention mechanism

The genuine intervention uses Flyvis 1.2.0's `register_state_hook`. The hook
operates after an Euler update and before outgoing source states are gathered.
During its recorded window it assigns zero to selected T4a-d internal activity.

The next update uses those changed states in recurrent synaptic currents.
This permits an imposed state change to affect cells outside the directly
forced population. Graph membership follows nonzero effective edges in the
pinned model. Recurrence prevents attributing every later difference to a
single isolated pathway.

The study uses identical visual inputs in intact, sham, intervened, restored
intact and repeated-intervention conditions. Gray adaptation remains intact.
Every condition begins from reconstructed adaptation. Parameter and buffer
hashes are checked and hooks are cleared even on failure.

The sham reproduces the hook plumbing without assigning the clamp. All tested
sham and restoration activity matched intact exactly. Repeated interventions
matched exactly. The authentic drone-camera sequence showed its first
non-forced change one model update after the first clamp.

The full-recording one-hop paired RMSE was 0.044348 model activity units for
that sequence. This is a descriptive effect size over dependent cells and
frames. It is not a biological confidence score or a flight-performance score.

## What the negative findings teach

The initial pooled T5 change feature missed all eight held-out looming cases.
Pooling removed spatial and directional information, motivating a new
preregistered investigation. The resulting outward-moment feature detected
three of eight looming trials with seven false positives among 48 controls.
That result left the neural detection gate unmet.

Classical image expansion worked on isolated disks against flat backgrounds
in 004A. In the broader 004A-R conditions it produced ten false positives among
48 controls. Its stronger result under simpler images did not generalize to
the registered gate.

The 004B depth-camera baseline detected three physical obstacles and alarmed on
one of five negative controls. The visible noncolliding decoy caused that false
alarm. The geometry oracle passed eight held-out flights with zero contacts,
using privileged simulator geometry. It provides a simulator reference for
bounded slowdown, hold and landing.

These experiments identify failures under the tested protocols. Small sample
sizes, one checkpoint, specific rendering and input conversion limit inference.
They do not determine a definitive biological mechanism for the failed readouts.

## Interactive instrument and future work

The browser replays the original body samples, sensory images and neural data.
It compares genuine recorded intervention conditions and exposes the measured
non-actuating body-state probe. The current flight is the same recorded
trajectory for both neural conditions.

The reusable contracts carry model identity, source identity, timestamps,
named signals, state variables and units. Future models and bodies can supply
adapters to these contracts. A legitimate closed-loop study would additionally
need validated sensory readouts, defined policies, timing and stability evidence,
matched causal motor experiments and safeguards appropriate to that simulation.

The present contribution is a reproducible computational intervention laboratory.
Its biological interpretations and future sensorimotor consequences remain
experimental.
