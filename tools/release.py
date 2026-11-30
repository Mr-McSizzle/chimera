"""Prepare reviewable source and static-site archives without publishing anything."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "chimera.release/1.0"
BLOCKED_PARTS = {".git", ".venv", ".venv-flyvis", "node_modules", "__pycache__",
                 ".netlify", ".vercel", ".wrangler"}
BLOCKED_PREFIXES = ("runs/", "frontend/dist/", "frontend/test-results/", "frontend/playwright-report/")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def allowed_source(name: str) -> bool:
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or BLOCKED_PARTS.intersection(path.parts):
        return False
    if name.startswith(BLOCKED_PREFIXES) or name.endswith(".tsbuildinfo"):
        return False
    return not (path.name.startswith(".env") and path.name != ".env.example")


def source_manifest(root: Path) -> dict:
    """Enumerate the actual tracked and untracked release candidates."""
    raw = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root,
    )
    candidates = sorted({name for name in raw.decode().split("\0") if name and allowed_source(name)})
    entries = {}
    for name in candidates:
        path = root / name
        if not path.is_file():
            continue
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Source symlink points outside repository: {name}")
        entries[name] = {"bytes": path.stat().st_size, "sha256": digest(path)}
    kiro = [name for name in entries if name.startswith(".kiro/")]
    if len(kiro) < 6 or "LICENSE" not in entries:
        raise ValueError("The source release requires the complete Kiro directory and license")
    return {
        "schema": SCHEMA,
        "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
        "working_tree_release": True,
        "files": entries,
        "kiro_files": kiro,
        "self_exclusion": "This generated manifest is packaged separately from its source file list.",
    }


def verify_bundle(directory: Path) -> dict:
    manifest = json.loads((directory / "source-manifest.json").read_text())
    with zipfile.ZipFile(directory / "chimera-source.zip") as archive:
        expected = {"chimera/" + name for name in manifest["files"]}
        if set(archive.namelist()) != expected:
            raise ValueError("Source archive file list mismatch")
        for name, reference in manifest["files"].items():
            payload = archive.read("chimera/" + name)
            if hashlib.sha256(payload).hexdigest() != reference["sha256"]:
                raise ValueError(f"Source archive checksum mismatch: {name}")
    website = json.loads((directory / "website-manifest.json").read_text())
    with zipfile.ZipFile(directory / "chimera-website.zip") as archive:
        if set(archive.namelist()) != set(website):
            raise ValueError("Website archive file list mismatch")
        for name, reference in website.items():
            if hashlib.sha256(archive.read(name)).hexdigest() != reference["sha256"]:
                raise ValueError(f"Website archive checksum mismatch: {name}")
    return {"source_files": len(manifest["files"]), "website_files": len(website),
            "kiro_files": len(manifest["kiro_files"])}


def prepare(root: Path, output: Path, scanner: Path | None = None) -> dict:
    """Package a reviewed working tree and a previously built static website."""
    manifest = source_manifest(root)
    dist = root / "frontend/dist"
    if not (dist / "index.html").is_file() or not (dist / "_headers").is_file():
        raise FileNotFoundError("Build frontend production output before preparing the release")
    output.mkdir(parents=True, exist_ok=False)
    stage = output / "review-source"
    for name in manifest["files"]:
        destination = stage / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, destination)
    scan = {"status": "NOT_RUN", "reason": "Supply --scanner with a Gitleaks binary"}
    if scanner:
        report = output / "source-secret-scan.json"
        result = subprocess.run(
            [str(scanner.resolve()), "dir", "--no-banner", "--redact",
             "--report-format=json", "--report-path=" + str(report.resolve()), str(stage.resolve())],
            capture_output=True, text=True,
        )
        (output / "source-secret-scan.log").write_text(result.stdout + result.stderr)
        scan = {"status": "PASS" if result.returncode == 0 else "REVIEW_REQUIRED",
                "returncode": result.returncode, "report": report.name}
    website = {}
    with zipfile.ZipFile(output / "chimera-source.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name in manifest["files"]:
            archive.write(stage / name, "chimera/" + name)
    with zipfile.ZipFile(output / "chimera-website.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(dist.rglob("*")):
            if path.is_file():
                name = str(path.relative_to(dist))
                website[name] = {"bytes": path.stat().st_size, "sha256": digest(path)}
                archive.write(path, name)
    (output / "source-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (output / "website-manifest.json").write_text(json.dumps(website, indent=2) + "\n")
    checked = verify_bundle(output)
    result = {
        "schema": SCHEMA, "status": "PREPARED", "archive_verification": checked,
        "source_secret_scan": scan, "public_application_url": None,
        "public_source_release_commit": None, "public_demo_video_url": None,
        "publication": "Operator action remains pending. No upload, commit, push or submission performed.",
    }
    (output / "release-status.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "verify"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--scanner", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args.root, args.output_dir, args.scanner)
    else:
        result = verify_bundle(args.output_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
