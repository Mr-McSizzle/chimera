"""Verify a chimera.lab-export/1.0 manifest against its packaged files.

This module is intentionally standard-library-only so it can run without
the physics or Flyvis environments installed.  It never modifies the manifest
or any of the files it checks.

Typical usage
-------------
    from pathlib import Path
    from tools.experiment_integrity import verify_manifest, IntegrityResult

    result = verify_manifest(Path("frontend/public/data/manifest.json"))
    if not result.ok:
        for failure in result.failures:
            print(failure)

Inspection API
--------------
    from tools.experiment_integrity import inspect_manifest, InspectionReport

    report = inspect_manifest(
        Path("frontend/public/data/manifest.json"),
        source_root=Path("/path/to/chimera"),   # optional
    )
    for entry in report.entries:
        print(entry.status, entry.path, entry.reason)

CLI
---
    python tools/experiment_integrity.py MANIFEST [--source-root ROOT]
                                                  [--format table|json]
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

SUPPORTED_SCHEMA = "chimera.lab-export/1.0"
_CHUNK = 1 << 16  # 64 KiB streaming chunks

# Inspection statuses
STATUS_VERIFIED = "VERIFIED"
STATUS_FAILED = "FAILED"
STATUS_MISSING = "MISSING"
STATUS_UNCHECKED = "UNCHECKED"


# ---------------------------------------------------------------------------
# Public result types — verify_manifest API
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FileResult:
    """Outcome for a single entry in the manifest ``files`` mapping."""

    path: str
    """The key as it appears in the manifest (relative, forward-slash)."""

    ok: bool
    """True only when the file passes every check."""

    reason: str
    """Human-readable explanation; empty string when ``ok`` is True."""


@dataclass(frozen=True)
class IntegrityResult:
    """Aggregate outcome of :func:`verify_manifest`."""

    manifest_path: Path
    """Absolute path to the manifest that was checked."""

    schema: str
    """Value of the ``schema`` field read from the manifest."""

    ok: bool
    """True only when every file passed and no structural error occurred."""

    failures: list[FileResult]
    """Every ``FileResult`` whose ``ok`` is False, in manifest order."""

    checked: int
    """Total number of entries that were examined."""


# ---------------------------------------------------------------------------
# Public result types — inspect_manifest API
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class InspectionEntry:
    """Outcome for one entry from either the ``files`` or ``sources`` mapping."""

    path: str
    """Key as it appears in the manifest."""

    scope: str
    """'files' for export-relative entries; 'sources' for original-root entries."""

    status: str
    """One of VERIFIED, FAILED, MISSING, or UNCHECKED."""

    reason: str
    """Human-readable detail; empty for VERIFIED."""


@dataclass(frozen=True)
class InspectionReport:
    """Aggregate outcome of :func:`inspect_manifest`."""

    manifest_path: Path
    """Absolute path to the manifest that was inspected."""

    schema: str
    """Value of the ``schema`` field read from the manifest."""

    source_root: Path | None
    """Absolute path to the project root, or None when not supplied."""

    entries: list[InspectionEntry]
    """All entries in manifest order: files section first, then sources."""

    n_verified: int
    n_failed: int
    n_missing: int
    n_unchecked: int

    @property
    def ok(self) -> bool:
        """True only when there are no FAILED or MISSING entries."""
        return self.n_failed == 0 and self.n_missing == 0


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _sha256_stream(path: Path) -> str:
    """Return the lowercase hex SHA-256 of *path* without loading it whole."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(_CHUNK):
            h.update(chunk)
    return h.hexdigest()


def _reject_unsafe_key(key: str) -> str | None:
    """Return an error string if *key* escapes the manifest directory, else None.

    Rejected patterns
    -----------------
    * Absolute POSIX paths (start with ``/``)
    * Windows drive paths (e.g. ``C:\\...`` or ``C:/...``)
    * UNC paths (start with ``\\\\`` or ``//``)
    * Any component that is ``..`` after splitting on both slash styles
    """
    # Windows drive letter: one ASCII letter followed by colon
    if len(key) >= 2 and key[1] == ":" and key[0].isalpha():
        return "Windows drive path"

    # UNC / absolute network path
    if key.startswith("//") or key.startswith("\\\\"):
        return "UNC or network path"

    # Absolute POSIX
    if key.startswith("/"):
        return "absolute path"

    # Backslash-based absolute (e.g. \Windows\...)
    if key.startswith("\\"):
        return "absolute path"

    # Traversal: check every component from both slash styles
    for part in PurePosixPath(key).parts:
        if part == "..":
            return "path traversal"
    for part in PureWindowsPath(key).parts:
        if part == "..":
            return "path traversal"

    return None


def _check_entry(manifest_dir: Path, key: str, ref: object) -> FileResult:
    """Validate one entry from the manifest ``files`` mapping."""

    # Structural integrity of the reference object
    if not isinstance(ref, dict):
        return FileResult(key, False, "reference is not a JSON object")

    recorded_sha = ref.get("sha256")
    recorded_bytes = ref.get("bytes")

    if not isinstance(recorded_sha, str) or len(recorded_sha) != 64:
        return FileResult(key, False, "sha256 field is missing or malformed")
    # bool subclasses int in Python; reject it explicitly before the int check.
    if isinstance(recorded_bytes, bool) or not isinstance(recorded_bytes, int) or recorded_bytes < 0:
        return FileResult(key, False, "bytes field is missing or not a non-negative integer")

    # Path safety
    unsafe_reason = _reject_unsafe_key(key)
    if unsafe_reason is not None:
        return FileResult(key, False, f"unsafe path ({unsafe_reason})")

    # Existence
    target = manifest_dir / key
    try:
        exists = target.exists()
    except OSError as exc:
        return FileResult(key, False, f"could not access path: {exc}")
    if not exists:
        return FileResult(key, False, "file not found")
    try:
        is_file = target.is_file()
    except OSError as exc:
        return FileResult(key, False, f"could not access path: {exc}")
    if not is_file:
        return FileResult(key, False, "path exists but is not a regular file")

    # Symlink / junction escape: resolve the real path and confirm it stays
    # inside the manifest directory.  Lexical checks alone cannot detect a
    # directory junction that points to a sibling tree outside manifest_dir.
    try:
        resolved_target = target.resolve()
        resolved_root = manifest_dir.resolve()
    except OSError as exc:
        return FileResult(key, False, f"could not resolve path: {exc}")
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError:
        return FileResult(
            key,
            False,
            "resolved path escapes the manifest directory (symlink or junction)",
        )

    # Byte count — cheap, done first
    try:
        actual_bytes = target.stat().st_size
    except OSError as exc:
        return FileResult(key, False, f"could not stat file: {exc}")
    if actual_bytes != recorded_bytes:
        return FileResult(
            key,
            False,
            f"byte count mismatch: recorded {recorded_bytes}, actual {actual_bytes}",
        )

    # SHA-256 — streamed to avoid loading large arrays into memory
    try:
        actual_sha = _sha256_stream(target)
    except OSError as exc:
        return FileResult(key, False, f"could not read file: {exc}")
    if actual_sha != recorded_sha:
        return FileResult(
            key,
            False,
            f"SHA-256 mismatch: recorded {recorded_sha}, actual {actual_sha}",
        )

    return FileResult(key, True, "")


def _file_result_to_inspection(result: FileResult, scope: str) -> InspectionEntry:
    """Convert a FileResult to an InspectionEntry, mapping ok/reason to status."""
    if result.ok:
        status = STATUS_VERIFIED
        reason = ""
    elif "not found" in result.reason:
        status = STATUS_MISSING
        reason = result.reason
    else:
        status = STATUS_FAILED
        reason = result.reason
    return InspectionEntry(path=result.path, scope=scope, status=status, reason=reason)


def _parse_manifest(manifest_path: Path) -> tuple[str, dict, dict]:
    """Parse and validate manifest structure.  Returns (schema, files, sources).

    Raises FileNotFoundError or ValueError for structural problems.
    """
    manifest_path = manifest_path.resolve()

    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")

    try:
        manifest = json.loads(manifest_path.read_bytes())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Manifest is not valid JSON: {exc}") from exc

    if not isinstance(manifest, dict):
        raise ValueError("Manifest root must be a JSON object")

    schema = manifest.get("schema")
    if schema is None:
        raise ValueError("Manifest is missing the 'schema' field")
    if not isinstance(schema, str):
        raise ValueError("'schema' field must be a string")
    if schema != SUPPORTED_SCHEMA:
        raise ValueError(
            f"Unsupported schema '{schema}'; "
            f"this verifier handles '{SUPPORTED_SCHEMA}' only"
        )

    files = manifest.get("files")
    if files is None:
        raise ValueError("Manifest is missing the 'files' mapping")
    if not isinstance(files, dict):
        raise ValueError("'files' must be a JSON object")

    # 'sources' is optional; default to empty dict if absent
    sources = manifest.get("sources", {})
    if not isinstance(sources, dict):
        raise ValueError("'sources' must be a JSON object")

    return schema, files, sources


# ---------------------------------------------------------------------------
# Public API — verify_manifest (preserved, unchanged behaviour)
# ---------------------------------------------------------------------------

def verify_manifest(manifest_path: Path) -> IntegrityResult:
    """Read a ``chimera.lab-export/1.0`` manifest and verify its ``files`` entries.

    The function streams file contents so it is safe to call on large exports.
    It never writes to disk.

    Parameters
    ----------
    manifest_path:
        Path to ``manifest.json``.  The ``files`` keys are resolved relative
        to its parent directory.

    Returns
    -------
    IntegrityResult
        Always returns a result; never raises for content problems.  Raises
        only for structural issues that make verification impossible:

        * ``FileNotFoundError`` – manifest file does not exist.
        * ``ValueError`` – manifest is not valid JSON, missing the ``schema``
          field, or declares an unsupported schema version.
    """
    manifest_path = manifest_path.resolve()
    schema, files, _sources = _parse_manifest(manifest_path)
    manifest_dir = manifest_path.parent
    failures: list[FileResult] = []

    for key, ref in files.items():
        result = _check_entry(manifest_dir, key, ref)
        if not result.ok:
            failures.append(result)

    return IntegrityResult(
        manifest_path=manifest_path,
        schema=schema,
        ok=len(failures) == 0,
        failures=failures,
        checked=len(files),
    )


# ---------------------------------------------------------------------------
# Public API — inspect_manifest (new)
# ---------------------------------------------------------------------------

def inspect_manifest(
    manifest_path: Path,
    source_root: Path | None = None,
) -> InspectionReport:
    """Inspect all entries in a ``chimera.lab-export/1.0`` manifest.

    Produces a per-entry status (VERIFIED / FAILED / MISSING / UNCHECKED) for
    both ``files`` (export-relative) and ``sources`` (original project root)
    sections of the manifest.

    ``files`` entries are always checked against files located relative to the
    manifest's parent directory.

    ``sources`` entries refer to the original project root.  When *source_root*
    is ``None``, they are labelled UNCHECKED with an explanatory reason rather
    than being presented as verified or failed.  When *source_root* is provided,
    they are checked against that directory using the same containment and
    integrity rules as ``files``.

    The function never raises for per-file problems.  It raises only for
    structural issues:

    * ``FileNotFoundError`` — manifest file does not exist.
    * ``ValueError`` — manifest is not valid JSON, missing required fields, or
      declares an unsupported schema version.

    Parameters
    ----------
    manifest_path:
        Path to ``manifest.json``.
    source_root:
        Optional path to the original project root for checking ``sources``
        entries.  When omitted those entries are UNCHECKED.

    Returns
    -------
    InspectionReport
    """
    manifest_path = manifest_path.resolve()
    schema, files, sources = _parse_manifest(manifest_path)
    manifest_dir = manifest_path.parent

    resolved_source_root: Path | None = None
    if source_root is not None:
        resolved_source_root = source_root.resolve()

    entries: list[InspectionEntry] = []

    # -- files section: checked against export directory --------------------
    for key, ref in files.items():
        result = _check_entry(manifest_dir, key, ref)
        entries.append(_file_result_to_inspection(result, "files"))

    # -- sources section: checked against source_root or labelled UNCHECKED -
    for key, ref in sources.items():
        if resolved_source_root is None:
            entries.append(InspectionEntry(
                path=key,
                scope="sources",
                status=STATUS_UNCHECKED,
                reason=(
                    "source reference not checked: no --source-root supplied. "
                    "These paths refer to the original project root, which is "
                    "not present in the export directory."
                ),
            ))
        else:
            result = _check_entry(resolved_source_root, key, ref)
            entries.append(_file_result_to_inspection(result, "sources"))

    n_verified = sum(1 for e in entries if e.status == STATUS_VERIFIED)
    n_failed = sum(1 for e in entries if e.status == STATUS_FAILED)
    n_missing = sum(1 for e in entries if e.status == STATUS_MISSING)
    n_unchecked = sum(1 for e in entries if e.status == STATUS_UNCHECKED)

    return InspectionReport(
        manifest_path=manifest_path,
        schema=schema,
        source_root=resolved_source_root,
        entries=entries,
        n_verified=n_verified,
        n_failed=n_failed,
        n_missing=n_missing,
        n_unchecked=n_unchecked,
    )


# ---------------------------------------------------------------------------
# CLI rendering helpers
# ---------------------------------------------------------------------------

def _render_table(report: InspectionReport) -> str:
    """Format an InspectionReport as a human-readable text table."""
    col_path = max((len(e.path) for e in report.entries), default=4)
    col_path = max(col_path, 4)
    col_scope = 7  # len("sources")
    col_status = 9  # len("UNCHECKED")

    header = (
        f"{'PATH':<{col_path}}  {'SCOPE':<{col_scope}}  {'STATUS':<{col_status}}  REASON"
    )
    sep = "-" * (col_path + 2 + col_scope + 2 + col_status + 2 + 40)

    lines = [
        f"Manifest : {report.manifest_path}",
        f"Schema   : {report.schema}",
        f"Source root: {report.source_root or '(not supplied)'}",
        "",
        header,
        sep,
    ]

    for e in report.entries:
        lines.append(
            f"{e.path:<{col_path}}  {e.scope:<{col_scope}}  {e.status:<{col_status}}  {e.reason}"
        )

    lines += [
        sep,
        f"VERIFIED={report.n_verified}  FAILED={report.n_failed}  "
        f"MISSING={report.n_missing}  UNCHECKED={report.n_unchecked}",
    ]
    return "\n".join(lines)


def _render_json(report: InspectionReport) -> str:
    """Format an InspectionReport as a JSON string."""
    data = {
        "manifest_path": str(report.manifest_path),
        "schema": report.schema,
        "source_root": str(report.source_root) if report.source_root else None,
        "counts": {
            "VERIFIED": report.n_verified,
            "FAILED": report.n_failed,
            "MISSING": report.n_missing,
            "UNCHECKED": report.n_unchecked,
        },
        "entries": [
            {
                "path": e.path,
                "scope": e.scope,
                "status": e.status,
                "reason": e.reason,
            }
            for e in report.entries
        ],
    }
    return json.dumps(data, indent=2)


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def _build_parser():  # type: ignore[return]
    """Build and return the argument parser (import-safe, no argparse side effects)."""
    import argparse  # local import keeps module usable without argparse in older Pythons

    parser = argparse.ArgumentParser(
        prog="experiment_integrity",
        description=(
            "Inspect a chimera.lab-export/1.0 manifest. "
            "Exits 0 when all checked entries are VERIFIED or UNCHECKED. "
            "Exits 1 when any entry is FAILED or MISSING. "
            "Exits 2 on structural errors (bad schema, corrupt manifest, etc.)."
        ),
    )
    parser.add_argument(
        "manifest",
        metavar="MANIFEST",
        help="Path to manifest.json",
    )
    parser.add_argument(
        "--source-root",
        metavar="ROOT",
        default=None,
        help=(
            "Path to the original project root. "
            "When given, 'sources' entries are checked against this directory. "
            "Without this flag, 'sources' entries are labelled UNCHECKED "
            "because they refer to the project root, not the export directory."
        ),
    )
    parser.add_argument(
        "--format",
        choices=["table", "json"],
        default="table",
        help="Output format (default: table).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI main function.  Returns an integer exit code.

    Exit codes
    ----------
    0   All entries are VERIFIED or UNCHECKED (no failures or missing files).
    1   One or more entries are FAILED or MISSING.
    2   Structural error: manifest not found, invalid JSON, unsupported schema,
        or other condition that prevents inspection.
    """
    parser = _build_parser()
    args = parser.parse_args(argv)

    source_root = Path(args.source_root) if args.source_root else None

    try:
        report = inspect_manifest(Path(args.manifest), source_root=source_root)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: could not read manifest: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(_render_json(report))
    else:
        print(_render_table(report))

    if report.n_failed > 0 or report.n_missing > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
