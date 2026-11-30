"""Verify the compact laboratory package against real saved research sources."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from chimera.backend.experiments.lab_export import Exporter, ROOT, digest, verify_export, public_metadata
from chimera.neural.observation import NeuralObservation
from chimera.vision.observation import CameraSequence

DATA = ROOT / "frontend/public/data"


class LaboratoryExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = json.loads((DATA / "index.json").read_text())
        cls.manifest = json.loads((DATA / "manifest.json").read_text())
        cls.record = json.loads((DATA / "surgery-drone_camera/recording.json").read_text())

    def test_bundle_checksums_and_schema(self):
        verify_export(DATA)
        self.assertEqual(len(self.index["recordings"]), 7)
        self.assertEqual(self.index["default_recording"], "surgery-drone_camera")

    def test_existing_export_destination_is_protected(self):
        before = digest(DATA / "manifest.json")
        with self.assertRaises(FileExistsError):
            Exporter(ROOT, DATA)
        self.assertEqual(digest(DATA / "manifest.json"), before)

    def test_corrupt_packaged_asset_fails_verification(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "index.json").write_text("corrupt")
            (root / "manifest.json").write_text(json.dumps({
                "schema": "chimera.lab-export/1.0",
                "files": {"index.json": {"sha256": "0" * 64}},
            }))
            with self.assertRaisesRegex(ValueError, "checksum"):
                verify_export(root)

    def test_sham_restoration_and_repeated_intervention_summaries_match(self):
        for entry in self.index["recordings"]:
            if entry["kind"] != "surgery":
                continue
            record = json.loads((DATA / entry["path"]).read_text())
            conditions = record["conditions"]
            self.assertEqual(conditions["intact"]["means"], conditions["sham"]["means"])
            self.assertEqual(conditions["intact"]["means"], conditions["intact_restored"]["means"])
            self.assertEqual(conditions["intervened"]["means"], conditions["intervened_repeat"]["means"])
            self.assertEqual(conditions["intact"]["time_s"], conditions["intervened"]["time_s"])

    def test_exported_sources_keep_original_content_hashes(self):
        available = [ROOT / name for name in self.manifest["sources"]]
        if not all(path.exists() for path in available):
            self.skipTest("Original ignored research inputs are required for source verification")
        for name, reference in self.manifest["sources"].items():
            with self.subTest(source=name):
                self.assertEqual(digest(ROOT / name), reference["sha256"])

    def test_authentic_population_summary_and_spatial_samples_match_source(self):
        source = ROOT / "runs/neural/milestone-005.20261129/drone_camera/intervened.npz"
        if not source.exists():
            self.skipTest("Regenerate Milestone 005 for raw-array comparison")
        original = NeuralObservation.load(source)
        exported = self.record["conditions"]["intervened"]
        spatial = exported["spatial"]
        values = np.fromfile(DATA / spatial["path"], dtype="<f4").reshape(spatial["shape"])
        indices = np.asarray(spatial["source_indices"])
        for population in ("T4a", "T5a"):
            selected = original.node_type == population
            np.testing.assert_array_equal(
                exported["means"][population],
                original.activity[:, selected].mean(axis=1, dtype=np.float64),
            )
            slot = self.record["layout"]["cell_types"].index(population)
            np.testing.assert_array_equal(values[:, slot], original.activity[indices][:, selected])
            np.testing.assert_array_equal(exported["time_s"], original.simulation_time_s)

    def test_atlas_pixels_are_unmodified_source_pixels(self):
        source = ROOT / "runs/vision/milestone-004b.gojWiK/results/held-out/solid_dim/camera.npz"
        if not source.exists():
            self.skipTest("Original 004B camera archive is required")
        camera = CameraSequence.load(source)
        meta = self.record["camera"]
        frame = meta["frames"][20]
        with Image.open(DATA / meta["atlas"]) as atlas:
            pixels = np.asarray(atlas.crop((frame["x"], frame["y"],
                frame["x"] + meta["width"], frame["y"] + meta["height"])))
        np.testing.assert_array_equal(pixels, camera.rgb[frame["source_index"]])
        self.assertEqual(frame["time_s"], camera.simulation_time_s[frame["source_index"]])

    def test_motion_and_negative_results_are_preserved(self):
        original = ROOT / "runs/vision/milestone-004b.gojWiK/results/held-out/solid_dim/flight.json"
        if original.exists():
            samples = json.loads(original.read_text())["telemetry"]
            self.assertEqual(self.record["flight"]["position"], [row["position_xyz_m"] for row in samples])
            self.assertEqual(self.record["flight"]["time_s"], [row["time_s"] for row in samples])
            np.testing.assert_allclose(np.linalg.norm(self.record["flight"]["quaternion"], axis=1), 1)
        findings = {row["id"]: row for row in self.index["findings"]}
        self.assertEqual(findings["004a"]["metrics"]["true_positives"], 0)
        self.assertEqual(findings["004ar"]["metrics"]["false_positives"], 7)
        self.assertEqual(findings["004b-camera"]["metrics"]["false_alarms"], 1)
        self.assertEqual(findings["004b-camera"]["status"], "FAILED")


class PublicMetadataTest(unittest.TestCase):
    def test_normalizes_paths_without_changing_scientific_values(self):
        original = {"path": str(ROOT / "runs/flight.json"), "values": [0.0, 1.23456789],
                    "url": "https://github.com/TuragaLab/flyvis"}
        clean = public_metadata(original)
        self.assertEqual(clean["path"], "runs/flight.json")
        self.assertEqual(clean["values"], original["values"])
        self.assertEqual(clean["url"], original["url"])
        self.assertNotEqual(clean["path"], original["path"])

    def test_public_json_contains_no_workstation_paths(self):
        for path in DATA.rglob("*.json"):
            text = path.read_text()
            self.assertNotIn("/home/", text)
            self.assertNotIn("/mnt/c/", text)

    def test_explicit_source_layout_supports_regenerated_trials(self):
        with tempfile.TemporaryDirectory() as directory:
            exporter = Exporter(ROOT, Path(directory) / "data", {"surgery": "runs/reproduction/surgery"})
            self.assertEqual(exporter.input_path("surgery", "old"), ROOT / "runs/reproduction/surgery")
