"""Offline paired neural intervention analysis of saved CHIMERA experiments."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import resource
import sys
from dataclasses import replace
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np

from chimera.backend.experiments.artifacts import validate_camera_run
from chimera.backend.experiments.surgical_artifacts import (
    CONDITIONS, SCHEMA, digest, link_surgery, reference, write_json,
)
from chimera.backend.experiments.telemetry import create_experiment_id
from chimera.neural.embodiment import NeuralSignals, RecordedBody, probe_recording
from chimera.neural.interventions import Intervention
from chimera.neural.observation import SCHEMA as OBSERVATION_SCHEMA, NeuralObservation
from chimera.neural.surgery_analysis import compare_activity
from chimera.vision.observation import FLYVIS_CONVERSION, CameraSequence, save_npz

PROTOCOL = Path(__file__).resolve().parents[3] / "docs/milestone-005-protocol.json"


def peak_rss_bytes() -> int:
    """Linux process-lifetime peak, including earlier conditions in this process."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def _body(report: dict) -> RecordedBody:
    samples = report["telemetry"]
    names = ("x", "y", "z", "roll", "pitch", "yaw", "vx", "vy", "vz")
    values = np.array([s["position_xyz_m"] + s["attitude_rpy_rad"] + s["velocity_xyz_m_s"]
                       for s in samples])
    return RecordedBody(report["experiment_id"], np.array([s["time_s"] for s in samples]),
                        names, ("m", "m", "m", "rad", "rad", "rad", "m/s", "m/s", "m/s"), values)


def _plot_and_atlas(output: Path, camera: CameraSequence, traces: dict, active: np.ndarray) -> list[dict]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    times = camera.simulation_time_s
    figure, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    for ax, group in zip(axes, ("direct", "one_hop", "other")):
        ax.plot(times, traces[group]["delta_rmse"], label=f"{group} paired activity RMSE")
        ax.axvspan(times[active][0], times[active][-1] + camera.dt_s, alpha=.15, color="orange")
        ax.set_ylabel("Model activity units")
        ax.legend(loc="upper right")
        ax.grid(alpha=.2)
    axes[-1].set_xlabel("Simulation time (s)")
    figure.suptitle("Internal population clamp and responses in non-forced model nodes")
    figure.tight_layout()
    figure.savefig(output / "comparison.png", dpi=150)
    plt.close(figure)

    stride = max(1, round(camera.metadata["camera_hz"] / 5))
    indices = np.arange(0, len(times), stride)
    height, width = camera.rgb.shape[1:3]
    columns = min(8, len(indices))
    atlas = Image.new("RGB", (columns * width, ((len(indices) + columns - 1) // columns) * height))
    frames = []
    for slot, frame in enumerate(indices):
        x, y = slot % columns * width, slot // columns * height
        atlas.paste(Image.fromarray(camera.rgb[frame]), (x, y))
        frames.append({"frame_index": int(frame), "physics_tick": int(camera.physics_tick[frame]),
                       "simulation_time_s": float(times[frame]), "atlas_xywh": [x, y, width, height]})
    atlas.save(output / "camera-atlas.png")
    return frames


def run_trial(
    model, camera_path: Path, output: Path, intervention: Intervention,
    *, experiment: Path | None = None,
) -> dict:
    """Save a new paired analysis and an augmented copy of a recorded flight report."""
    from chimera.neural.surgery import FlyvisSurgery

    started = perf_counter()
    camera = CameraSequence.load(camera_path)
    intervention.active_frames(camera.simulation_time_s)
    adapter = FlyvisSurgery(model)
    groups = adapter.topology(intervention)
    source_report = json.loads(experiment.read_text()) if experiment else None
    if source_report:
        validate_camera_run(source_report, camera.metadata, len(camera.rgb))
    output.mkdir(parents=True, exist_ok=False)
    config = intervention.to_dict()
    source_id = source_report["experiment_id"] if source_report else camera.metadata["provenance"]["fixture"]
    trial_id = create_experiment_id()
    luminance = camera.to_flyvis_luminance(model.input_uv)
    selection = output / "selection.npz"
    save_npz(selection, node_index=model.node_index, node_type=model.node_type,
             node_uv=model.node_uv, node_role=model.node_role, **groups)
    conditions, audits, hook_evidence = {}, {}, {}
    baseline = None
    modified = None
    compact_traces = {}
    checks = {}
    comparisons = {}
    frame_count = len(luminance)
    for name in CONDITIONS:
        mode = {"intact": "intact", "sham": "sham", "intervened": "clamp",
                "intact_restored": "intact", "intervened_repeat": "clamp"}[name]
        result = adapter.predict(luminance, camera.simulation_time_s, camera.dt_s,
                                 replace(intervention, mode=mode))
        audit = {**result.audit, "process_lifetime_peak_rss_bytes": peak_rss_bytes()}
        observation = NeuralObservation(
            metadata={
                "schema": OBSERVATION_SCHEMA, "inference_api": "1.0",
                "camera_schema": camera.metadata["schema"], "camera_archive_sha256": digest(camera_path),
                "camera": camera.metadata, "frame_count": frame_count, "dt_s": camera.dt_s,
                "image_conversion": FLYVIS_CONVERSION, "model": model.provenance,
                "inference_wall_s_including_adaptation": audit["inference_wall_s_including_adaptation_and_audit"],
                "processing": {"device": "cpu", "gray_adaptation_s": 1.,
                               "process_lifetime_peak_rss_bytes": audit["process_lifetime_peak_rss_bytes"]},
                "intervention": audit,
            },
            physics_tick=camera.physics_tick, simulation_time_s=camera.simulation_time_s,
            luminance=luminance, input_uv=model.input_uv, activity=result.activity,
            node_index=model.node_index, node_type=model.node_type,
        )
        path = output / f"{name}.npz"
        observation.save(path, overwrite=False)
        save_npz(output / f"{name}-hook.npz", overwrite=False,
                 active=result.active, simulation_time_s=camera.simulation_time_s,
                 pre_clamp_mean=result.pre_clamp_mean, post_clamp_mean=result.post_clamp_mean)
        conditions[name] = reference(path, output, OBSERVATION_SCHEMA)
        hook_evidence[name] = reference(output / f"{name}-hook.npz", output, "chimera.internal-hook-evidence/1.0")
        audits[name] = audit
        if name == "intact":
            baseline = result.activity
        elif name == "sham":
            checks["sham_exactly_matches_intact"] = np.array_equal(baseline, result.activity)
        elif name == "intervened":
            comparisons, compact_traces = compare_activity(
                baseline, result.activity, model.node_type, groups, result.active,
            )
            checks["internal_clamp_verified"] = (
                audit["hook_calls"] == frame_count and audit["maximum_internal_clamp_error"] == 0
                and np.all(result.activity[result.active][:, groups["direct"]] == intervention.value)
            )
            modified = result.activity
        elif name == "intact_restored":
            checks["restored_intact_exact"] = np.array_equal(baseline, result.activity)
        else:
            checks["repeated_intervention_exact"] = np.array_equal(modified, result.activity)
        checks[f"{name}_weights_unchanged"] = audit["weights_before_sha256"] == audit["weights_after_sha256"]
        checks[f"{name}_hooks_cleared"] = audit["hooks_cleared"]
        print(f"{source_id} {name}: {audit['inference_wall_s_including_adaptation_and_audit']:.3f} s", flush=True)
        del observation, result
    active = intervention.active_frames(camera.simulation_time_s)
    frames = _plot_and_atlas(output, camera, compact_traces, active)
    browser = {
        "schema": "chimera.surgery-browser/1.0", "trial_id": trial_id,
        "source_id": source_id, "model_id": model.provenance["model_id"],
        "simulation_time_s": camera.simulation_time_s.tolist(),
        "physics_tick": camera.physics_tick.tolist(), "active": active.tolist(),
        "groups": {name: {key: value.tolist() for key, value in values.items()}
                   for name, values in compact_traces.items()},
        "condition_audits": audits, "camera_atlas": reference(output / "camera-atlas.png", output, "image/png"), "camera_frames": frames,
        "roles": {"direct": "forced nodes", "one_hop": "non-forced targets of nonzero outgoing edges",
                  "other": "remaining non-forced nodes, potentially reachable by recurrence"},
    }
    if source_report:
        def signals(which: str) -> NeuralSignals:
            return NeuralSignals(source_id, model.provenance["model_id"], camera.simulation_time_s,
                                 tuple(compact_traces),
                                 np.column_stack([t[which] for t in compact_traces.values()]))
        probe = probe_recording(
            _body(source_report), signals("intact_mean"), signals("intervened_mean"),
            max_age_s=1/source_report["config"]["control_hz"],
        )
        write_json(output / "embodiment-probe.json", probe)
        browser["embodiment_probe"] = reference(output / "embodiment-probe.json", output, probe["schema"])
    write_json(output / "browser.json", browser)
    sources = {name: digest(Path(__file__).resolve().parents[3] / name) for name in (
        "chimera/neural/surgery.py", "chimera/neural/interventions.py",
        "chimera/neural/surgery_analysis.py", "chimera/neural/embodiment.py",
        "chimera/backend/experiments/surgery_experiment.py",
        "chimera/backend/experiments/surgical_artifacts.py",
    )}
    record = {
        "schema": SCHEMA, "experiment_id": trial_id, "baseline_experiment_id": source_id,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_camera": reference(camera_path, output, camera.metadata["schema"]),
        "source_experiment": reference(experiment, output, "chimera.experiment-report")
        if experiment else None,
        "frame_count": frame_count, "dt_s": camera.dt_s, "intervention": config,
        "model": model.provenance, "selection": reference(selection, output, "chimera.node-selection/1.0"),
        "conditions": conditions, "audits": audits, "hook_evidence": hook_evidence,
        "comparisons": comparisons,
        "validation": {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks},
        "browser": reference(output / "browser.json", output, browser["schema"]),
        "provenance": {
            "source_files_sha256": sources, "python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {name: version(name) for name in ("flyvis", "torch", "numpy")},
            "compute": "single-thread deterministic CPU",
            "gray_adaptation": "intact gray 0.5, 1 s before every condition",
        },
        "measurement": {"trial_wall_s_through_exports": perf_counter() - started,
                        "process_lifetime_peak_rss_bytes": peak_rss_bytes()},
        "limitations": [
            "One pretrained model and one fixed intervention; descriptive paired effects.",
            "One-hop sets identify graph neighbors, not isolated causal pathways in a recurrent network.",
            "Clamping the modeled state is an idealized computational intervention.",
            "No flight policy uses these signals. Recorded body states are identical for every condition.",
            "The 004A, 004A-R and 004B perception failures remain unchanged.",
        ],
    }
    # Convert NumPy scalars to native JSON booleans in the validation record.
    record["validation"]["checks"] = {key: bool(value) for key, value in checks.items()}
    write_json(output / "report.json", record)
    if experiment:
        link_surgery(experiment, output / "report.json", output / "flight-linked.json")
    return record


def run_study(
    camera: Path, experiment: Path, fixtures: Path, output: Path, *,
    cell_types: tuple[str, ...] | None = None,
) -> dict:
    """Run the frozen five-condition study using existing recorded visual inputs."""
    import torch
    from chimera.neural.inference import FlyvisInference

    started = perf_counter()
    protocol = json.loads(PROTOCOL.read_text())
    types = tuple(protocol["cell_types"]) if cell_types is None else cell_types
    # Validate inputs and all windows before creating any artifacts.
    report = json.loads(experiment.read_text())
    inputs = [(name, fixtures / f"{name}.npz", protocol["fixture_window_s"])
              for name in ("stationary", "moving", "looming")]
    inputs.append(("drone_camera", camera, protocol["camera_window_s"]))
    for _, path, window in inputs:
        sequence = CameraSequence.load(path)
        Intervention(types, *window, value=protocol["value"]).active_frames(sequence.simulation_time_s)
    sequence = CameraSequence.load(camera)
    validate_camera_run(report, sequence.metadata, len(sequence.rgb))
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "protocol.json", {**protocol, "cell_types": list(types)})
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    start = perf_counter()
    model = FlyvisInference()
    load_s = perf_counter() - start
    from chimera.neural.surgery import FlyvisSurgery
    FlyvisSurgery(model).selection(Intervention(types, *protocol["fixture_window_s"]))
    trials = {}
    for name, path, window in inputs:
        trials[name] = run_trial(
            model, path, output / name, Intervention(types, *window, value=protocol["value"]),
            experiment=experiment if name == "drone_camera" else None,
        )
    summary = {
        "schema": "chimera.surgery-study/1.0", "protocol_sha256": digest(output / "protocol.json"),
        "status": "PASS" if all(t["validation"]["status"] == "PASS" for t in trials.values()) else "FAIL",
        "trials": {name: reference(output / name / "report.json", output, SCHEMA) for name in trials},
        "model_load_wall_s": load_s, "total_wall_s": perf_counter() - started,
        "process_lifetime_peak_rss_bytes": peak_rss_bytes(),
    }
    write_json(output / "study.json", summary)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=Path, required=True)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, default=Path("runs/vision/milestone-003b"))
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--cell-types", nargs="+", help="Documented labels; default is frozen T4a-d selection.")
    args = parser.parse_args()
    try:
        summary = run_study(args.camera, args.experiment, args.fixtures, args.output_dir,
                            cell_types=tuple(args.cell_types) if args.cell_types else None)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.exit(2, f"Neural surgery error: {exc}\n")
    print(f"Study {summary['status']}. Wrote {args.output_dir / 'study.json'}")
    return 0 if summary["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
