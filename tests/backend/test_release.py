"""Release selection, preservation and archive integrity regression tests."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[2] / "tools/release.py"
spec = importlib.util.spec_from_file_location("chimera_release", MODULE)
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class SourceReleaseTest(unittest.TestCase):
    def test_private_and_generated_paths_are_excluded(self):
        for path in ("runs/neural/full.npz", ".env", "frontend/.env.production",
                     ".venv/bin/python", "frontend/node_modules/x/index.js",
                     "frontend/dist/index.html", ".netlify/state.json", "../outside"):
            with self.subTest(path=path):
                self.assertFalse(release.allowed_source(path))

    def test_kiro_authentic_data_and_source_remain_eligible(self):
        for path in (".kiro/specs/chimera/tasks.md", "LICENSE", "frontend/package-lock.json",
                     "frontend/public/data/surgery-drone_camera/intact-spatial.f32",
                     ".env.example", "chimera/neural/surgery.py"):
            self.assertTrue(release.allowed_source(path))

    def test_source_and_website_archives_verify_and_detect_corruption(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            for index in range(6):
                path = root / f".kiro/specs/evidence-{index}.md"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("genuine test evidence")
            (root / "LICENSE").write_text("MIT")
            (root / "README.md").write_text("release test fixture")
            (root / ".env").write_text("PRIVATE_VALUE=test")
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "add", "LICENSE"], cwd=root, check=True)
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "commit", "-qm", "test fixture"], cwd=root, check=True)
            dist = root / "frontend/dist"
            dist.mkdir(parents=True)
            (dist / "index.html").write_text("<html>recorded laboratory</html>")
            (dist / "_headers").write_text("/*\n  X-Content-Type-Options: nosniff\n")
            output = Path(directory) / "release"
            result = release.prepare(root, output)
            self.assertEqual(result["archive_verification"]["kiro_files"], 6)
            self.assertEqual(result["source_secret_scan"]["status"], "NOT_RUN")
            manifest = json.loads((output / "source-manifest.json").read_text())
            self.assertNotIn(".env", manifest["files"])
            self.assertNotIn("frontend/dist/index.html", manifest["files"])
            with self.assertRaises(FileExistsError):
                release.prepare(root, output)
            (output / "chimera-website.zip").write_bytes(b"broken")
            with self.assertRaises(Exception):
                release.verify_bundle(output)
