"""Export compact, checksum-linked laboratory replays from authentic artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image

from chimera.backend.experiments.surgical_artifacts import SurgicalExperiment, digest, read_reference
from chimera.neural.observation import NeuralObservation
from chimera.vision.observation import CameraSequence

SCHEMA = "chimera.lab-export/1.0"
ROOT = Path(__file__).resolve().parents[3]
POPULATIONS = ("T4a", "T4b", "T4c", "T4d", "T5a", "T5b", "T5c", "T5d")
CONDITIONS = ("intact", "sham", "intervened", "intact_restored", "intervened_repeat")


def public_metadata(value):
    """Normalize descriptive workstation paths without changing measured values."""
    if isinstance(value, dict):
        return {key: public_metadata(item) for key, item in value.items()}
    if isinstance(value, list):
        return [public_metadata(item) for item in value]
    if isinstance(value, str):
        prefix = str(ROOT) + "/"
        if value.startswith(prefix):
            return value[len(prefix):]
        if value.startswith(("/home/", "/mnt/", "C:\\Users\\")):
            return "local-file:" + value.replace("\\", "/").rsplit("/", 1)[-1]
    return value


def write_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(public_metadata(value), stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def rpy_quaternion(rpy: list[float]) -> list[float]:
    """Convert recorded PyBullet XYZ Euler angles to camera/world XYZW orientation."""
    x, y, z = np.asarray(rpy, dtype=float) / 2
    sx, sy, sz = np.sin([x, y, z])
    cx, cy, cz = np.cos([x, y, z])
    return [float(sx*cy*cz-cx*sy*sz), float(cx*sy*cz+sx*cy*sz),
            float(cx*cy*sz-sx*sy*cz), float(cx*cy*cz+sx*sy*sz)]


def flight_data(report: dict) -> dict:
    """Preserve every recorded flight sample and its authoritative simulation clock."""
    samples = report["telemetry"]
    return {
        "experiment_id": report["experiment_id"], "config": report["config"],
        "simulation_info": report["simulation_info"], "success": report["success"],
        "metrics": {k:v for k,v in report["metrics"].items() if k != "obstacle_safety"},
        "safety": {k:v for k,v in report["metrics"].get("obstacle_safety", {}).items()
                   if k != "target_trace"},
        "errors": report["errors"], "software_versions": report["software_versions"],
        "time_s": [sample["time_s"] for sample in samples],
        "position": [sample["position_xyz_m"] for sample in samples],
        "quaternion": [rpy_quaternion(sample["attitude_rpy_rad"]) for sample in samples],
        "velocity": [sample["velocity_xyz_m_s"] for sample in samples],
        "attitude": [sample["attitude_rpy_rad"] for sample in samples],
        "phase": [sample["phase"] for sample in samples],
        "contact": [sample["ground_contact"] for sample in samples],
    }


class Exporter:
    """Require a new destination and register content hashes for all source dependencies."""

    def __init__(self, root: Path, output: Path, sources: dict[str, str] | None = None) -> None:
        self.root = root.resolve()
        self.output = output.resolve()
        self.output.mkdir(parents=True, exist_ok=False)
        self.sources: dict[str, dict] = {}
        self.input_layout = sources or {}

    def input_path(self, name: str, default: str) -> Path:
        """Resolve original or regenerated source locations from an explicit layout."""
        return self.root / self.input_layout.get(name, default)

    def source(self, path: Path) -> Path:
        path = path.resolve()
        name = str(path.relative_to(self.root))
        if name not in self.sources:
            self.sources[name] = {"sha256": digest(path), "bytes": path.stat().st_size}
        return path

    def camera(self, source: Path, directory: Path) -> dict:
        source = self.source(source)
        sequence = CameraSequence.load(source)
        stride = max(1, round(sequence.metadata["camera_hz"] / 5))
        indices = np.arange(0, len(sequence.rgb), stride)
        height, width = sequence.rgb.shape[1:3]
        columns = min(8, len(indices))
        atlas = Image.new("RGB", (columns*width, ((len(indices)+columns-1)//columns)*height))
        frames = []
        for slot, frame in enumerate(indices):
            x, y = slot % columns*width, slot//columns*height
            atlas.paste(Image.fromarray(sequence.rgb[frame]), (x,y))
            frames.append({"time_s": float(sequence.simulation_time_s[frame]),
                           "tick": int(sequence.physics_tick[frame]), "source_index": int(frame),
                           "x": x, "y": y})
        atlas.save(directory/"camera.png")
        return {"atlas": f"{directory.name}/camera.png", "width": width, "height": height,
                "columns": columns, "atlas_width": atlas.width, "atlas_height": atlas.height,
                "frames": frames, "native_hz": sequence.metadata["camera_hz"], "display_hz": 5,
                "metadata": sequence.metadata, "source_sha256": self.sources[str(source.relative_to(self.root))]["sha256"]}

    def neural(
        self, path: Path, directory: Path, condition: str, layout: dict | None = None,
    ) -> tuple[dict, dict]:
        path = self.source(path)
        observation = NeuralObservation.load(path)
        times = observation.simulation_time_s
        if layout is None:
            # Selection is exported from the same upstream identifiers as the actual activities.
            lattice = np.load(directory/"selection-source.npz", allow_pickle=False) if (directory/"selection-source.npz").exists() else None
            if lattice is None:
                raise ValueError("Population spatial coordinates require a verified node table")
            with lattice:
                indices = [np.flatnonzero(observation.node_type == name) for name in POPULATIONS]
                if any(len(index) != 721 for index in indices):
                    raise ValueError("Expected 721 documented retinotopic nodes per population")
                layout = {
                    "cell_types": list(POPULATIONS),
                    "node_ids": [observation.node_index[index].tolist() for index in indices],
                    "uv": [lattice["node_uv"][index].tolist() for index in indices],
                    "label": "Computational retinotopy in Flyvis axial coordinates",
                }
        indices = [np.array(ids, dtype=int) for ids in layout["node_ids"]]
        if any(not np.all(observation.node_type[index] == name) for name,index in zip(POPULATIONS,indices)):
            raise ValueError("Population identifiers disagree with recorded node types")
        snapshot_index = np.arange(0, len(times), max(1, round(1/observation.metadata["dt_s"]/4)))
        spatial = np.stack([observation.activity[snapshot_index][:,index] for index in indices], axis=1)
        spatial.astype("<f4").tofile(directory/f"{condition}-spatial.f32")
        means = {name: observation.activity[:,index].mean(axis=1,dtype=np.float64).tolist()
                 for name,index in zip(POPULATIONS,indices)}
        result = {
            "time_s": times.tolist(), "ticks": observation.physics_tick.tolist(),
            "means": means, "metadata": observation.metadata,
            "spatial": {"path": f"{directory.name}/{condition}-spatial.f32",
                        "time_s": times[snapshot_index].tolist(), "source_indices": snapshot_index.tolist(),
                        "shape": list(spatial.shape), "dtype": "float32-le", "display_hz": 4,
                        "minimum": float(spatial.min()), "maximum": float(spatial.max())},
        }
        return result, layout

    def surgery(self, name: str, trial: Path, *, title: str) -> dict:
        manifest_path = self.source(trial/"report.json")
        study = SurgicalExperiment.load(manifest_path)
        record = study.record
        camera_path = read_reference(trial,record["source_camera"])
        directory = self.output/name
        directory.mkdir()
        selection = self.source(read_reference(trial,record["selection"]))
        shutil.copyfile(selection,directory/"selection-source.npz")
        # The node table remains compact and preserves original identifiers.
        camera = self.camera(camera_path,directory)
        layout = None
        conditions = {}
        for condition in CONDITIONS:
            path = read_reference(trial,record["conditions"][condition])
            conditions[condition],layout = self.neural(path,directory,condition,layout)
        # Full condition validation and source hashes stay in the summary.
        body = None
        if record["source_experiment"]:
            source = self.source(read_reference(trial,record["source_experiment"]))
            body = flight_data(json.loads(source.read_text()))
            probe = self.source(trial/"embodiment-probe.json")
            shutil.copyfile(probe,directory/"body-probe.json")
        compact = json.loads(self.source(trial/"browser.json").read_text())
        result = {
            "schema": "chimera.lab-recording/1.0", "id": name, "title": title,
            "kind": "surgery", "role": "REPLAY", "duration_s": conditions["intact"]["time_s"][-1],
            "camera": camera, "flight": body, "layout": layout, "conditions": conditions,
            "intervention": record["intervention"], "audits": record["audits"],
            "validation": record["validation"], "comparisons": record["comparisons"],
            "group_traces": compact["groups"], "model": record["model"],
            "source_manifest_sha256": digest(manifest_path),
            "baseline_experiment_id": record["baseline_experiment_id"], "limitations": record["limitations"],
        }
        write_json(directory/"recording.json",result)
        print(f"Exported {name}",flush=True)
        return {"id":name,"title":title,"kind":"surgery","path":f"{name}/recording.json",
                "duration_s":result["duration_s"],"status":"Computational intervention verified"}

    def flight(self, name: str, source: Path, title: str, *, camera: Path | None = None,
               neural: Path | None = None, selection: Path | None = None) -> dict:
        source = self.source(source)
        report = json.loads(source.read_text())
        directory=self.output/name
        directory.mkdir()
        result={"schema":"chimera.lab-recording/1.0","id":name,"title":title,"kind":"flight","role":"REPLAY",
                "duration_s":report["telemetry"][-1]["time_s"],"flight":flight_data(report),
                "camera":self.camera(camera,directory) if camera else None,"conditions":{},
                "layout":None,"model":None,"intervention":None,
                "source_report_sha256":digest(source)}
        if neural:
            selection=self.source(selection)
            shutil.copyfile(selection,directory/"selection-source.npz")
            result["conditions"]["intact"],result["layout"]=self.neural(neural,directory,"intact")
            result["model"]=result["conditions"]["intact"]["metadata"]["model"]
        write_json(directory/"recording.json",result)
        return {"id":name,"title":title,"kind":"flight","path":f"{name}/recording.json",
                "duration_s":result["duration_s"],"status":"Flight passed" if report["success"] else "Recorded collision"}

    def findings(self) -> list[dict]:
        a_path=self.source(self.input_path("readout_evaluation", "runs/neural/milestone-004a.gIA7HD/evaluation.json"))
        r_path=self.source(self.input_path("recovery_evaluation", "runs/neural/milestone-004ar.U89hnA/results/evaluation.json"))
        b_path=self.source(self.input_path("safety", "runs/vision/milestone-004b.gojWiK/results")/"evaluation.json")
        a,r,b=[json.loads(path.read_text()) for path in (a_path,r_path,b_path)]
        return [
            {"id":"004a","title":"Pooled neural looming readout","status":"FAILED",
             "description":"Selected pooled T5 change missed every held-out looming trial.",
             "metrics":a["held_out_results"]["t5_change"],"gate":a["held_out_gate"],
             "source":str(a_path.relative_to(self.root)),"sha256":digest(a_path)},
            {"id":"004ar","title":"Spatial neural readout recovery","status":"FAILED",
             "description":"Outward moment and classical expansion exceeded their registered error limits.",
             "metrics":r["held_out_results"]["outward_moment"],
             "baseline":r["held_out_results"]["image_expansion"],"gate":r["gate"],
             "protocol_discrepancy":"Protocol describes seeded polarity. Implementation balances polarity by fixed group index.",
             "source":str(r_path.relative_to(self.root)),"sha256":digest(r_path)},
            {"id":"004b-oracle","title":"Privileged geometry oracle","status":"PASSED",
             "description":"All eight held-out flights passed with zero obstacle contacts. Geometry was available to the oracle.",
             "metrics":b["physics_trials"],"source":str(b_path.relative_to(self.root)),"sha256":digest(b_path)},
            {"id":"004b-camera","title":"Depth-camera obstacle awareness","status":"FAILED",
             "description":"Three physical obstacles detected. One of five negative controls alarmed, exceeding the 10% limit.",
             "metrics":b["perception"],"source":str(b_path.relative_to(self.root)),"sha256":digest(b_path)},
        ]

    def finish(self, recordings: list[dict]) -> dict:
        findings=self.findings()
        index={
            "schema":SCHEMA,"default_recording":"surgery-drone_camera","recordings":recordings,"findings":findings,
            "contract":{"schema":"chimera.embodiment-probe/1.0",
                        "flow":["Simulated environment","Recorded camera","Pretrained Flyvis","Measured activity","Experimental comparison"],
                        "body_state_alignment":"Latest recorded state at or before the neural frame. Age is retained.",
                        "role":"Non-actuating recorded observation"},
            "scientific_scope":"Causal changes inside the numerical visual model. Biological behavior and neural flight control remain unvalidated.",
            "population_notes":{
                "T4":"T4a–d are Flyvis cell-type labels associated with modeled ON-motion pathways. Subtype direction conventions require separate calibration.",
                "T5":"T5a–d are Flyvis cell-type labels associated with modeled OFF-motion pathways. Activity here establishes no reliable obstacle detector.",
                "spatial":"Retinotopic axial coordinates from the model node table. This view shows computational positions, without anatomical 3D geometry."},
        }
        write_json(self.output/"index.json",index)
        files={}
        for path in sorted(self.output.rglob("*")):
            if path.is_file():
                files[str(path.relative_to(self.output))]={"sha256":digest(path),"bytes":path.stat().st_size}
        manifest={"schema":SCHEMA,"sources":self.sources,"files":files,
                  "exporter_sha256":digest(Path(__file__)),
                  "transformations":{"motion":"Every recorded sample, with analytic Euler-to-quaternion conversion",
                                     "camera":"Unmodified source RGB pixels in a 5 Hz atlas",
                                     "neural_means":"Float64 arithmetic mean of original activity for each documented cell type",
                                     "spatial":"Lossless little-endian float32 samples at 4 Hz",
                                     "timestamps":"Original simulated timestamps. Playback uses the latest past sample.",
                                     "public_paths":"Descriptive workstation paths normalized. Original source hashes retained."}}
        write_json(self.output/"manifest.json",manifest)
        return manifest


def export_lab(root: Path, output: Path, sources: dict[str, str] | None = None) -> dict:
    exporter=Exporter(root,output,sources)
    surgery=exporter.input_path("surgery", "runs/neural/milestone-005.20261129")
    recordings=[exporter.surgery("surgery-"+name,surgery/name,title=title) for name,title in (
        ("drone_camera","Embodied visual intervention"),("stationary","Stationary visual field"),
        ("moving","Translating visual field"),("looming","Expanding visual field"))]
    b=exporter.input_path("safety", "runs/vision/milestone-004b.gojWiK/results")
    recordings.append(exporter.flight("collision",b/"unshielded/flight.json","Unshielded collision control"))
    recordings.append(exporter.flight("decoy",b/"held-out/near_decoy/flight.json","Visual decoy / false alarm",
                                     camera=b/"held-out/near_decoy/camera.npz"))
    recordings.append(exporter.flight("hover",exporter.input_path("hover_report", "runs/neural/milestone-003c.2TJHoK/hover-experiment.json"),"Stable hover / neural observation",
                                     camera=exporter.input_path("hover_camera", "runs/vision/milestone-003b/hover-camera.npz"),
                                     neural=exporter.input_path("hover_neural", "runs/neural/milestone-003c.2TJHoK/hover-repeat.npz"),selection=surgery/"drone_camera/selection.npz"))
    manifest=exporter.finish(recordings)
    verify_export(output)
    return manifest


def verify_export(output: Path) -> None:
    """Verify every packaged asset and reject non-finite or incomplete replay clocks."""
    manifest=json.loads((output/"manifest.json").read_text())
    if manifest["schema"]!=SCHEMA:
        raise ValueError("Unsupported laboratory export")
    for name,ref in manifest["files"].items():
        if digest(output/name)!=ref["sha256"]:
            raise ValueError(f"Export checksum mismatch: {name}")
    index=json.loads((output/"index.json").read_text())
    if index["default_recording"] not in {entry["id"] for entry in index["recordings"]}:
        raise ValueError("Default recording is missing")
    for entry in index["recordings"]:
        record=json.loads((output/entry["path"]).read_text())
        if record["schema"]!="chimera.lab-recording/1.0" or record["id"]!=entry["id"]:
            raise ValueError("Invalid recording schema or identity")
        for condition in record["conditions"].values():
            times=np.asarray(condition["time_s"])
            if not len(times) or np.any(np.diff(times)<=0) or not np.isfinite(times).all():
                raise ValueError("Invalid neural clock")
            for values in condition["means"].values():
                if len(values)!=len(times) or not np.isfinite(values).all():
                    raise ValueError("Neural summaries disagree with their clock")
            spatial=condition["spatial"]
            if (output/spatial["path"]).stat().st_size != int(np.prod(spatial["shape"]))*4:
                raise ValueError("Invalid spatial array size")


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--root",type=Path,default=ROOT)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--sources-json",type=Path,help="Source layout for regenerated research artifacts.")
    args=parser.parse_args()
    if args.verify:verify_export(args.output_dir)
    else:export_lab(args.root,args.output_dir,json.loads(args.sources_json.read_text()) if args.sources_json else None)
    print(f"Verified {args.output_dir}")


if __name__=="__main__":
    main()
