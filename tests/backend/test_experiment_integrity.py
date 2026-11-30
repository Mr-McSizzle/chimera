"""Unit tests for tools/experiment_integrity.py.

All tests use synthetic temporary byte files; no scientific artifacts are
read or modified.  The real export at frontend/public/data/ is verified
independently by Codex.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

# ---------------------------------------------------------------------------
# Import under test — standard-library-only module; no physics/Flyvis needed
# ---------------------------------------------------------------------------
from tools.experiment_integrity import (
    FileResult,
    IntegrityResult,
    InspectionEntry,
    InspectionReport,
    SUPPORTED_SCHEMA,
    STATUS_VERIFIED,
    STATUS_FAILED,
    STATUS_MISSING,
    STATUS_UNCHECKED,
    _reject_unsafe_key,
    _sha256_stream,
    inspect_manifest,
    verify_manifest,
    main,
    _render_table,
    _render_json,
)

# ---------------------------------------------------------------------------
# Helpers shared by multiple test cases
# ---------------------------------------------------------------------------

_SCHEMA = SUPPORTED_SCHEMA  # "chimera.lab-export/1.0"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_manifest(
    directory: Path,
    files: dict[str, bytes],
    sources: dict[str, bytes] | None = None,
    source_dir: Path | None = None,
) -> Path:
    """Write *files* to *directory* and return the path to a valid manifest.

    If *sources* is provided, write those files to *source_dir* (which must
    exist) and record them in the manifest's ``sources`` section.
    """
    file_entries: dict[str, dict] = {}
    for name, content in files.items():
        (directory / name).parent.mkdir(parents=True, exist_ok=True)
        (directory / name).write_bytes(content)
        file_entries[name] = {
            "sha256": _sha256_bytes(content),
            "bytes": len(content),
        }

    source_entries: dict[str, dict] = {}
    if sources and source_dir is not None:
        for name, content in sources.items():
            (source_dir / name).parent.mkdir(parents=True, exist_ok=True)
            (source_dir / name).write_bytes(content)
            source_entries[name] = {
                "sha256": _sha256_bytes(content),
                "bytes": len(content),
            }

    manifest = {
        "schema": _SCHEMA,
        "sources": source_entries,
        "files": file_entries,
    }
    path = directory / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# _reject_unsafe_key
# ---------------------------------------------------------------------------

class UnsafeKeyTest(unittest.TestCase):
    """Path-safety filter rejects dangerous references before touching the filesystem."""

    def test_normal_relative_path_is_accepted(self) -> None:
        """Simple relative paths in the manifest are permitted."""
        self.assertIsNone(_reject_unsafe_key("recordings/flight.json"))

    def test_nested_relative_path_is_accepted(self) -> None:
        """Multi-level relative paths without traversal are permitted."""
        self.assertIsNone(_reject_unsafe_key("a/b/c/d.bin"))

    def test_absolute_posix_path_is_rejected(self) -> None:
        """Keys starting with / are absolute POSIX paths and must be rejected."""
        result = _reject_unsafe_key("/etc/passwd")
        self.assertIsNotNone(result)
        self.assertIn("absolute", result)

    def test_windows_drive_path_is_rejected(self) -> None:
        """Drive-letter paths like C:/... must not escape the manifest directory."""
        result = _reject_unsafe_key("C:/Windows/system32/drivers")
        self.assertIsNotNone(result)
        self.assertIn("drive", result.lower())

    def test_windows_drive_lowercase_is_rejected(self) -> None:
        """Lower-case drive letters are equally rejected."""
        result = _reject_unsafe_key("c:/secret")
        self.assertIsNotNone(result)

    def test_unc_path_is_rejected(self) -> None:
        """UNC paths (//server/share) must be rejected."""
        result = _reject_unsafe_key("//server/share/file.json")
        self.assertIsNotNone(result)

    def test_dotdot_traversal_is_rejected(self) -> None:
        """Path components of '..' escape the manifest directory."""
        result = _reject_unsafe_key("recording/../../../etc/passwd")
        self.assertIsNotNone(result)
        self.assertIn("traversal", result)

    def test_dotdot_at_start_is_rejected(self) -> None:
        """Leading '..' must be caught."""
        result = _reject_unsafe_key("../outside.json")
        self.assertIsNotNone(result)

    def test_backslash_absolute_is_rejected(self) -> None:
        r"""Backslash-rooted paths like \Windows\... must be rejected."""
        result = _reject_unsafe_key("\\Windows\\System32")
        self.assertIsNotNone(result)


# ---------------------------------------------------------------------------
# _sha256_stream
# ---------------------------------------------------------------------------

class StreamHashTest(unittest.TestCase):
    """Streaming SHA-256 matches hashlib reference for various file sizes."""

    def _assert_hash_matches(self, data: bytes) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blob.bin"
            path.write_bytes(data)
            self.assertEqual(_sha256_stream(path), _sha256_bytes(data))

    def test_empty_file(self) -> None:
        """Empty file hashes to the well-known SHA-256 of zero bytes."""
        self._assert_hash_matches(b"")

    def test_small_file(self) -> None:
        """Short payload is hashed correctly."""
        self._assert_hash_matches(b"hello chimera")

    def test_multi_chunk_file(self) -> None:
        """Files larger than the streaming chunk size are hashed correctly."""
        # Slightly over 2 × 64 KiB to cross chunk boundaries twice
        self._assert_hash_matches(bytes(range(256)) * 600)


# ---------------------------------------------------------------------------
# verify_manifest — happy path
# ---------------------------------------------------------------------------

class VerifyManifestValidTest(unittest.TestCase):
    """verify_manifest succeeds when every file matches its recorded hash."""

    def test_single_file_passes(self) -> None:
        """A manifest with one correct entry returns ok=True."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"data.bin": b"\x00\x01\x02"})
            result = verify_manifest(path)
        self.assertIsInstance(result, IntegrityResult)
        self.assertTrue(result.ok)
        self.assertEqual(result.failures, [])
        self.assertEqual(result.checked, 1)
        self.assertEqual(result.schema, _SCHEMA)

    def test_multiple_files_all_pass(self) -> None:
        """Every entry passes when files are intact."""
        payload = {
            "index.json": b'{"key": "value"}',
            "sub/array.f32": bytes(16),
        }
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, payload)
            result = verify_manifest(path)
        self.assertTrue(result.ok)
        self.assertEqual(result.checked, 2)
        self.assertEqual(result.failures, [])

    def test_result_manifest_path_is_absolute(self) -> None:
        """manifest_path in the result is always absolute."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"x.bin": b"x"})
            result = verify_manifest(path)
        self.assertTrue(result.manifest_path.is_absolute())


# ---------------------------------------------------------------------------
# verify_manifest — deliberate corruption
# ---------------------------------------------------------------------------

class VerifyManifestCorruptedTest(unittest.TestCase):
    """verify_manifest reports failures for files whose content has changed."""

    def _corrupt_and_verify(self, original: bytes, mutation: bytes) -> IntegrityResult:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            # Build manifest with original content, then overwrite with mutation
            path = _write_manifest(d, {"payload.bin": original})
            (d / "payload.bin").write_bytes(mutation)
            return verify_manifest(path)

    def test_single_flipped_byte_causes_sha_failure(self) -> None:
        """Flipping one byte makes the SHA-256 mismatch visible."""
        data = b"authentic content for chimera test"
        corrupted = bytearray(data)
        corrupted[5] ^= 0xFF
        result = self._corrupt_and_verify(data, bytes(corrupted))
        self.assertFalse(result.ok)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("SHA-256", result.failures[0].reason)

    def test_truncated_file_fails_byte_count_first(self) -> None:
        """Truncation is caught by the byte-count check before SHA-256."""
        data = b"original data that is longer"
        result = self._corrupt_and_verify(data, data[:5])
        self.assertFalse(result.ok)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("byte count", result.failures[0].reason)

    def test_appended_byte_fails_byte_count(self) -> None:
        """Adding a byte is caught by the byte-count check."""
        data = b"base"
        result = self._corrupt_and_verify(data, data + b"\x00")
        self.assertFalse(result.ok)
        self.assertIn("byte count", result.failures[0].reason)

    def test_replaced_with_same_length_different_content_fails_sha(self) -> None:
        """Same size but different bytes must fail SHA-256, not byte count."""
        original = b"AAAA"
        replacement = b"BBBB"
        result = self._corrupt_and_verify(original, replacement)
        self.assertFalse(result.ok)
        self.assertIn("SHA-256", result.failures[0].reason)

    def test_multiple_corrupted_files_all_reported(self) -> None:
        """Every corrupted entry appears in the failures list."""
        payload = {
            "a.bin": b"file-a",
            "b.bin": b"file-b",
            "c.bin": b"file-c",
        }
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, payload)
            # Corrupt two of the three files
            (d / "a.bin").write_bytes(b"XXXX")
            (d / "c.bin").write_bytes(b"YYYY")
            result = verify_manifest(path)
        self.assertFalse(result.ok)
        failed_keys = {f.path for f in result.failures}
        self.assertIn("a.bin", failed_keys)
        self.assertIn("c.bin", failed_keys)
        self.assertNotIn("b.bin", failed_keys)
        self.assertEqual(result.checked, 3)

    def test_passing_entries_produce_no_failure_record(self) -> None:
        """Intact files are not represented in the failures list."""
        payload = {"good.bin": b"intact", "bad.bin": b"intact"}
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, payload)
            (d / "bad.bin").write_bytes(b"mutated!")
            result = verify_manifest(path)
        self.assertFalse(result.ok)
        self.assertEqual(len(result.failures), 1)
        self.assertEqual(result.failures[0].path, "bad.bin")
        self.assertFalse(result.failures[0].ok)


# ---------------------------------------------------------------------------
# verify_manifest — missing files
# ---------------------------------------------------------------------------

class VerifyManifestMissingTest(unittest.TestCase):
    """verify_manifest reports missing files clearly."""

    def test_missing_file_produces_failure(self) -> None:
        """A file listed in the manifest that does not exist is reported."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"present.bin": b"here"})
            # Manually add a ghost entry without creating the file
            manifest = json.loads(path.read_text())
            manifest["files"]["absent.bin"] = {
                "sha256": "a" * 64,
                "bytes": 999,
            }
            path.write_text(json.dumps(manifest), encoding="utf-8")
            result = verify_manifest(path)
        self.assertFalse(result.ok)
        absent = next(f for f in result.failures if f.path == "absent.bin")
        self.assertIn("not found", absent.reason)

    def test_manifest_itself_missing_raises(self) -> None:
        """FileNotFoundError is raised when the manifest path does not exist."""
        with self.assertRaises(FileNotFoundError):
            verify_manifest(Path("/nonexistent/path/manifest.json"))


# ---------------------------------------------------------------------------
# verify_manifest — unsupported schema
# ---------------------------------------------------------------------------

class VerifyManifestSchemaTest(unittest.TestCase):
    """Manifests with wrong or missing schemas are rejected with ValueError."""

    def _manifest_with_schema(self, schema_value: object) -> Path:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            manifest = {"schema": schema_value, "files": {}}
            path = d / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            # Return path; TemporaryDirectory is NOT cleaned up yet.
            # We capture the path and return before exiting the context so the
            # test can call verify_manifest while the directory is still alive.
            self._tmpdir = tmp  # keep reference so caller's context manager works
            return path

    def test_unsupported_schema_raises_value_error(self) -> None:
        """An unrecognised schema string raises ValueError with 'schema' in message."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({"schema": "chimera.lab-export/99.0", "files": {}}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError) as ctx:
                verify_manifest(path)
        self.assertIn("schema", str(ctx.exception).lower())

    def test_missing_schema_field_raises_value_error(self) -> None:
        """A manifest without a 'schema' field raises ValueError."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_text(json.dumps({"files": {}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_manifest(path)

    def test_malformed_json_raises_value_error(self) -> None:
        """Non-JSON manifest content raises ValueError."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_bytes(b"{not valid json")
            with self.assertRaises(ValueError):
                verify_manifest(path)

    def test_correct_schema_string_does_not_raise(self) -> None:
        """Correct schema passes schema validation (empty files dict is fine)."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({"schema": _SCHEMA, "files": {}}),
                encoding="utf-8",
            )
            result = verify_manifest(path)
        self.assertEqual(result.schema, _SCHEMA)
        self.assertTrue(result.ok)
        self.assertEqual(result.checked, 0)


# ---------------------------------------------------------------------------
# verify_manifest — unsafe paths in files mapping
# ---------------------------------------------------------------------------

class VerifyManifestUnsafePathTest(unittest.TestCase):
    """Entries with unsafe keys are rejected without touching the filesystem."""

    def _manifest_with_key(self, key: str) -> tuple[Path, Path]:
        """Return (tmpdir, manifest_path) for a manifest containing one unsafe key."""
        d = Path(tempfile.mkdtemp())
        manifest = {
            "schema": _SCHEMA,
            "files": {
                key: {"sha256": "b" * 64, "bytes": 0},
            },
        }
        path = d / "manifest.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return d, path

    def tearDown(self) -> None:
        # Temp dirs from _manifest_with_key are small; GC cleans them on Windows.
        pass

    def test_absolute_posix_key_is_rejected(self) -> None:
        """An absolute POSIX path in files mapping is rejected as unsafe."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({
                    "schema": _SCHEMA,
                    "files": {"/etc/passwd": {"sha256": "c" * 64, "bytes": 0}},
                }),
                encoding="utf-8",
            )
            result = verify_manifest(path)
        self.assertFalse(result.ok)
        self.assertIn("unsafe", result.failures[0].reason)

    def test_traversal_key_is_rejected(self) -> None:
        """A key with '..' traversal is rejected as unsafe."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({
                    "schema": _SCHEMA,
                    "files": {"../secret.txt": {"sha256": "d" * 64, "bytes": 0}},
                }),
                encoding="utf-8",
            )
            result = verify_manifest(path)
        self.assertFalse(result.ok)
        self.assertIn("unsafe", result.failures[0].reason)

    def test_windows_drive_key_is_rejected(self) -> None:
        """A Windows drive path in the files mapping is rejected as unsafe."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({
                    "schema": _SCHEMA,
                    "files": {"C:/Windows/system32/evil.dll": {"sha256": "e" * 64, "bytes": 0}},
                }),
                encoding="utf-8",
            )
            result = verify_manifest(path)
        self.assertFalse(result.ok)
        self.assertIn("unsafe", result.failures[0].reason)

    def test_safe_key_is_not_rejected(self) -> None:
        """A normal relative key does not trigger the unsafe-path guard."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            content = b"safe content"
            (d / "recording.json").write_bytes(content)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({
                    "schema": _SCHEMA,
                    "files": {
                        "recording.json": {
                            "sha256": _sha256_bytes(content),
                            "bytes": len(content),
                        }
                    },
                }),
                encoding="utf-8",
            )
            result = verify_manifest(path)
        self.assertTrue(result.ok)
        self.assertEqual(result.failures, [])


# ---------------------------------------------------------------------------
# verify_manifest — malformed reference objects
# ---------------------------------------------------------------------------

class VerifyManifestMalformedRefTest(unittest.TestCase):
    """Entries with structurally invalid reference objects are reported as failures."""

    def _run_with_ref(self, ref: object) -> IntegrityResult:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            manifest = {
                "schema": _SCHEMA,
                "files": {"file.bin": ref},
            }
            path = d / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            return verify_manifest(path)

    def test_null_reference_is_a_failure(self) -> None:
        """null in place of a reference object produces a failure, not a crash."""
        result = self._run_with_ref(None)
        self.assertFalse(result.ok)
        self.assertEqual(len(result.failures), 1)

    def test_missing_sha256_field_is_a_failure(self) -> None:
        """A reference without 'sha256' is reported as malformed."""
        result = self._run_with_ref({"bytes": 10})
        self.assertFalse(result.ok)
        self.assertIn("sha256", result.failures[0].reason)

    def test_wrong_length_sha256_is_a_failure(self) -> None:
        """A sha256 value that is not 64 hex characters is rejected."""
        result = self._run_with_ref({"sha256": "abc", "bytes": 10})
        self.assertFalse(result.ok)
        self.assertIn("sha256", result.failures[0].reason)

    def test_missing_bytes_field_is_a_failure(self) -> None:
        """A reference without 'bytes' is reported as malformed."""
        result = self._run_with_ref({"sha256": "f" * 64})
        self.assertFalse(result.ok)
        self.assertIn("bytes", result.failures[0].reason)

    def test_negative_bytes_field_is_a_failure(self) -> None:
        """A negative byte count is structurally invalid."""
        result = self._run_with_ref({"sha256": "f" * 64, "bytes": -1})
        self.assertFalse(result.ok)


# ---------------------------------------------------------------------------
# FileResult and IntegrityResult are immutable
# ---------------------------------------------------------------------------

class ResultImmutabilityTest(unittest.TestCase):
    """Frozen dataclasses reject attribute mutation."""

    def test_file_result_is_frozen(self) -> None:
        """FileResult instances cannot be mutated after construction."""
        fr = FileResult("some/path", True, "")
        with self.assertRaises((AttributeError, TypeError)):
            fr.ok = False  # type: ignore[misc]

    def test_integrity_result_is_frozen(self) -> None:
        """IntegrityResult instances cannot be mutated after construction."""
        ir = IntegrityResult(
            manifest_path=Path("/tmp/manifest.json"),
            schema=_SCHEMA,
            ok=True,
            failures=[],
            checked=0,
        )
        with self.assertRaises((AttributeError, TypeError)):
            ir.ok = False  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Regression: boolean byte counts must be rejected (bool subclasses int)
# ---------------------------------------------------------------------------

class VerifyManifestBoolBytesTest(unittest.TestCase):
    """bytes=True and bytes=False must be rejected even though bool subclasses int."""

    def _run_with_bool_bytes(self, value: bool) -> IntegrityResult:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            # Write a real 1-byte file so size=1 would otherwise pass for True.
            content = b"\x00"
            (d / "file.bin").write_bytes(content)
            manifest = {
                "schema": _SCHEMA,
                "files": {
                    "file.bin": {
                        "sha256": _sha256_bytes(content),
                        "bytes": value,  # True == 1, False == 0 in Python
                    }
                },
            }
            path = d / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            return verify_manifest(path)

    def test_bytes_true_is_rejected(self) -> None:
        """bytes=true (JSON) is a boolean, not an integer, and must be rejected."""
        result = self._run_with_bool_bytes(True)
        self.assertFalse(result.ok)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("bytes", result.failures[0].reason)

    def test_bytes_false_is_rejected(self) -> None:
        """bytes=false (JSON) is a boolean, not an integer, and must be rejected."""
        result = self._run_with_bool_bytes(False)
        self.assertFalse(result.ok)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("bytes", result.failures[0].reason)

    def test_bytes_integer_zero_is_accepted(self) -> None:
        """bytes=0 as a genuine integer is valid for an empty file."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            content = b""
            (d / "empty.bin").write_bytes(content)
            manifest = {
                "schema": _SCHEMA,
                "files": {
                    "empty.bin": {
                        "sha256": _sha256_bytes(content),
                        "bytes": 0,
                    }
                },
            }
            path = d / "manifest.json"
            path.write_text(json.dumps(manifest), encoding="utf-8")
            result = verify_manifest(path)
        self.assertTrue(result.ok)


# ---------------------------------------------------------------------------
# Regression: directory junction / symlink escape must be rejected
# ---------------------------------------------------------------------------

class VerifyManifestSymlinkEscapeTest(unittest.TestCase):
    """A directory link inside the manifest tree that targets outside must be rejected."""

    def test_symlink_escape_is_rejected(self) -> None:
        """File accessed through a symlink pointing outside manifest_dir is rejected."""
        try:
            with tempfile.TemporaryDirectory() as outside_tmp:
                with tempfile.TemporaryDirectory() as manifest_tmp:
                    outside = Path(outside_tmp)
                    manifest_dir = Path(manifest_tmp)

                    # Place a real file outside the manifest directory.
                    secret = outside / "secret.bin"
                    content = b"outside content"
                    secret.write_bytes(content)

                    # Create a symlink (or junction on Windows) inside
                    # manifest_dir that points to the outside directory.
                    link_dir = manifest_dir / "linked"
                    try:
                        link_dir.symlink_to(outside, target_is_directory=True)
                    except (OSError, NotImplementedError):
                        self.skipTest("Cannot create directory symlink on this platform")

                    # Build a manifest whose key traverses through the link.
                    key = "linked/secret.bin"
                    manifest = {
                        "schema": _SCHEMA,
                        "files": {
                            key: {
                                "sha256": _sha256_bytes(content),
                                "bytes": len(content),
                            }
                        },
                    }
                    path = manifest_dir / "manifest.json"
                    path.write_text(json.dumps(manifest), encoding="utf-8")

                    result = verify_manifest(path)

            self.assertFalse(result.ok)
            self.assertEqual(len(result.failures), 1)
            self.assertIn("escapes", result.failures[0].reason)
        except OSError:
            self.skipTest("Symlink creation requires elevated privileges on this platform")

    def test_ordinary_file_in_root_still_passes(self) -> None:
        """A regular file (no symlink) inside the manifest directory is unaffected."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            content = b"normal content"
            (d / "normal.bin").write_bytes(content)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({
                    "schema": _SCHEMA,
                    "files": {
                        "normal.bin": {
                            "sha256": _sha256_bytes(content),
                            "bytes": len(content),
                        }
                    },
                }),
                encoding="utf-8",
            )
            result = verify_manifest(path)
        self.assertTrue(result.ok)
        self.assertEqual(result.failures, [])


# ===========================================================================
# NEW: inspect_manifest API tests
# ===========================================================================

# ---------------------------------------------------------------------------
# inspect_manifest — basic structure
# ---------------------------------------------------------------------------

class InspectManifestStructureTest(unittest.TestCase):
    """inspect_manifest returns an InspectionReport with correct shape."""

    def test_returns_inspection_report(self) -> None:
        """Return type is InspectionReport."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"data.bin": b"test"})
            report = inspect_manifest(path)
        self.assertIsInstance(report, InspectionReport)

    def test_manifest_path_is_absolute(self) -> None:
        """manifest_path in the report is always absolute."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"x.bin": b"x"})
            report = inspect_manifest(path)
        self.assertTrue(report.manifest_path.is_absolute())

    def test_schema_is_recorded(self) -> None:
        """Report records the schema string from the manifest."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {})
            report = inspect_manifest(path)
        self.assertEqual(report.schema, _SCHEMA)

    def test_no_source_root_recorded_as_none(self) -> None:
        """When source_root is omitted, report.source_root is None."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {})
            report = inspect_manifest(path)
        self.assertIsNone(report.source_root)

    def test_source_root_recorded_when_given(self) -> None:
        """When source_root is provided it is stored as an absolute path."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                d = Path(export_tmp)
                path = _write_manifest(d, {})
                report = inspect_manifest(path, source_root=Path(source_tmp))
        self.assertIsNotNone(report.source_root)
        self.assertTrue(report.source_root.is_absolute())

    def test_report_is_frozen(self) -> None:
        """InspectionReport instances cannot be mutated after construction."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {})
            report = inspect_manifest(path)
        with self.assertRaises((AttributeError, TypeError)):
            report.n_verified = 999  # type: ignore[misc]

    def test_inspection_entry_is_frozen(self) -> None:
        """InspectionEntry instances cannot be mutated after construction."""
        entry = InspectionEntry("some/path", "files", STATUS_VERIFIED, "")
        with self.assertRaises((AttributeError, TypeError)):
            entry.status = STATUS_FAILED  # type: ignore[misc]


# ---------------------------------------------------------------------------
# inspect_manifest — files section statuses
# ---------------------------------------------------------------------------

class InspectManifestFilesStatusTest(unittest.TestCase):
    """Files entries in the manifest produce correct VERIFIED/FAILED/MISSING statuses."""

    def test_intact_file_is_verified(self) -> None:
        """An unmodified file produces a VERIFIED entry."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"ok.bin": b"good"})
            report = inspect_manifest(path)
        self.assertEqual(len(report.entries), 1)
        entry = report.entries[0]
        self.assertEqual(entry.path, "ok.bin")
        self.assertEqual(entry.scope, "files")
        self.assertEqual(entry.status, STATUS_VERIFIED)
        self.assertEqual(entry.reason, "")

    def test_corrupted_file_is_failed(self) -> None:
        """A file with a changed SHA-256 produces a FAILED entry."""
        # Use equal-length replacement so byte count matches; SHA-256 must catch it.
        original = b"original"   # 8 bytes
        tampered = b"Original"   # 8 bytes — same length, different hash
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"data.bin": original})
            (d / "data.bin").write_bytes(tampered)
            report = inspect_manifest(path)
        self.assertEqual(report.entries[0].status, STATUS_FAILED)
        self.assertIn("SHA-256", report.entries[0].reason)

    def test_missing_file_is_missing(self) -> None:
        """A file listed in the manifest that does not exist produces a MISSING entry."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"present.bin": b"here"})
            # Add a ghost entry
            manifest = json.loads(path.read_text())
            manifest["files"]["ghost.bin"] = {"sha256": "a" * 64, "bytes": 10}
            path.write_text(json.dumps(manifest), encoding="utf-8")
            report = inspect_manifest(path)
        ghost = next(e for e in report.entries if e.path == "ghost.bin")
        self.assertEqual(ghost.status, STATUS_MISSING)
        self.assertEqual(ghost.scope, "files")

    def test_counts_reflect_mixed_statuses(self) -> None:
        """n_verified, n_failed, n_missing are accurate for a mixed manifest."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {
                "good.bin": b"intact",
                "bad.bin": b"intact",
            })
            # Add a missing entry
            manifest = json.loads(path.read_text())
            manifest["files"]["absent.bin"] = {"sha256": "b" * 64, "bytes": 5}
            path.write_text(json.dumps(manifest), encoding="utf-8")
            # Corrupt bad.bin
            (d / "bad.bin").write_bytes(b"changed!")
            report = inspect_manifest(path)
        self.assertEqual(report.n_verified, 1, "Only 'good.bin' should verify")
        self.assertEqual(report.n_failed, 1, "Only 'bad.bin' should fail")
        self.assertEqual(report.n_missing, 1, "Only 'absent.bin' should be missing")
        self.assertEqual(report.n_unchecked, 0)
        self.assertFalse(report.ok)

    def test_all_verified_ok_is_true(self) -> None:
        """ok is True when all files are VERIFIED."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"a.bin": b"a", "b.bin": b"b"})
            report = inspect_manifest(path)
        self.assertTrue(report.ok)
        self.assertEqual(report.n_verified, 2)

    def test_scan_continues_after_failed_entry(self) -> None:
        """A failed entry does not prevent subsequent entries from being checked."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {
                "first.bin": b"first",
                "second.bin": b"second",
                "third.bin": b"third",
            })
            (d / "first.bin").write_bytes(b"corrupted")
            report = inspect_manifest(path)
        statuses = {e.path: e.status for e in report.entries}
        self.assertEqual(statuses["first.bin"], STATUS_FAILED)
        self.assertEqual(statuses["second.bin"], STATUS_VERIFIED)
        self.assertEqual(statuses["third.bin"], STATUS_VERIFIED)

    def test_unreadable_file_reported_as_failed_not_crash(self) -> None:
        """An unreadable file (PermissionError injected via mock) is FAILED, not a crash.

        Uses unittest.mock to inject PermissionError for one file's read while
        a second real file still verifies.  No filesystem ACL changes; portable
        across all platforms.
        """
        import io
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            # Write two real files so both pass structural checks (exist, correct size).
            path = _write_manifest(d, {
                "locked.bin": b"secret",
                "good.bin": b"public",
            })
            locked_path = d / "locked.bin"
            good_path = d / "good.bin"

            original_open = Path.open

            def selective_open(self_path, mode="r", **kwargs):
                if self_path.resolve() == locked_path.resolve() and "b" in mode:
                    raise PermissionError("controlled read denial")
                return original_open(self_path, mode, **kwargs)

            with patch.object(Path, "open", selective_open):
                report = inspect_manifest(path)

        statuses = {e.path: e.status for e in report.entries}
        # locked.bin must be FAILED (OSError caught), not VERIFIED, not a crash
        self.assertEqual(statuses["locked.bin"], STATUS_FAILED)
        # good.bin must still be VERIFIED — inspection continues after the error
        self.assertEqual(statuses["good.bin"], STATUS_VERIFIED)

        # CLI must also survive: OSError → stderr + exit 2.
        # We test this by raising PermissionError from inspect_manifest itself.
        import io as _io
        from unittest.mock import patch as _patch

        with tempfile.TemporaryDirectory() as tmp2:
            d2 = Path(tmp2)
            path2 = _write_manifest(d2, {"x.bin": b"x"})
            stderr_buf = _io.StringIO()
            stdout_buf = _io.StringIO()
            with _patch("tools.experiment_integrity.inspect_manifest",
                        side_effect=OSError("simulated manifest-level read error")):
                with _patch("sys.stderr", stderr_buf), _patch("sys.stdout", stdout_buf):
                    code = main([str(path2)])
        self.assertEqual(code, 2)
        self.assertIn("error", stderr_buf.getvalue().lower())


# ---------------------------------------------------------------------------
# inspect_manifest — sources section: no source_root → UNCHECKED
# ---------------------------------------------------------------------------

class InspectManifestSourcesUncheckedTest(unittest.TestCase):
    """Without --source-root, sources entries are UNCHECKED, never VERIFIED or FAILED."""

    def _make_manifest_with_source(self, export_dir: Path, source_dir: Path) -> Path:
        """Write a manifest with one file entry and one source entry."""
        return _write_manifest(
            export_dir,
            files={"export.bin": b"export content"},
            sources={"runs/original.json": b"original content"},
            source_dir=source_dir,
        )

    def test_sources_are_unchecked_without_source_root(self) -> None:
        """Sources entries are UNCHECKED when no source_root is given."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = self._make_manifest_with_source(export_dir, source_dir)
                report = inspect_manifest(path)  # no source_root
        source_entries = [e for e in report.entries if e.scope == "sources"]
        self.assertEqual(len(source_entries), 1)
        self.assertEqual(source_entries[0].status, STATUS_UNCHECKED)

    def test_unchecked_reason_explains_missing_source_root(self) -> None:
        """The UNCHECKED reason mentions that no source-root was supplied."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = self._make_manifest_with_source(export_dir, source_dir)
                report = inspect_manifest(path)
        source_entries = [e for e in report.entries if e.scope == "sources"]
        self.assertIn("source-root", source_entries[0].reason.lower().replace("_", "-"))

    def test_unchecked_does_not_make_ok_false(self) -> None:
        """ok is True when the only non-VERIFIED entries are UNCHECKED."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = self._make_manifest_with_source(export_dir, source_dir)
                report = inspect_manifest(path)
        self.assertTrue(report.ok)
        self.assertEqual(report.n_unchecked, 1)
        self.assertEqual(report.n_verified, 1)

    def test_files_still_verified_when_sources_unchecked(self) -> None:
        """File entries are still VERIFIED even when sources are UNCHECKED."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = self._make_manifest_with_source(export_dir, source_dir)
                report = inspect_manifest(path)
        file_entries = [e for e in report.entries if e.scope == "files"]
        self.assertTrue(all(e.status == STATUS_VERIFIED for e in file_entries))


# ---------------------------------------------------------------------------
# inspect_manifest — sources section: with source_root → real check
# ---------------------------------------------------------------------------

class InspectManifestSourcesCheckedTest(unittest.TestCase):
    """With --source-root, sources entries are verified against the given root."""

    def test_intact_source_is_verified(self) -> None:
        """An intact source file at source_root is VERIFIED."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = _write_manifest(
                    export_dir,
                    files={"export.bin": b"e"},
                    sources={"runs/src.json": b"source content"},
                    source_dir=source_dir,
                )
                report = inspect_manifest(path, source_root=source_dir)
        source_entries = [e for e in report.entries if e.scope == "sources"]
        self.assertEqual(source_entries[0].status, STATUS_VERIFIED)

    def test_corrupted_source_is_failed(self) -> None:
        """A source file with changed content is FAILED when source_root is given."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = _write_manifest(
                    export_dir,
                    files={"export.bin": b"e"},
                    sources={"runs/src.json": b"original"},
                    source_dir=source_dir,
                )
                # Corrupt the source file
                (source_dir / "runs" / "src.json").write_bytes(b"tampered")
                report = inspect_manifest(path, source_root=source_dir)
        source_entries = [e for e in report.entries if e.scope == "sources"]
        self.assertEqual(source_entries[0].status, STATUS_FAILED)
        self.assertFalse(report.ok)

    def test_missing_source_is_missing(self) -> None:
        """A source file absent from source_root is MISSING."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                # Record the source in the manifest but do not write the file
                manifest = {
                    "schema": _SCHEMA,
                    "sources": {
                        "runs/missing.json": {"sha256": "c" * 64, "bytes": 42}
                    },
                    "files": {},
                }
                path = export_dir / "manifest.json"
                path.write_text(json.dumps(manifest), encoding="utf-8")
                report = inspect_manifest(path, source_root=source_dir)
        source_entries = [e for e in report.entries if e.scope == "sources"]
        self.assertEqual(source_entries[0].status, STATUS_MISSING)

    def test_no_unchecked_when_source_root_given(self) -> None:
        """No UNCHECKED entries remain when source_root is explicitly provided."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = _write_manifest(
                    export_dir,
                    files={"export.bin": b"e"},
                    sources={"runs/src.json": b"src"},
                    source_dir=source_dir,
                )
                report = inspect_manifest(path, source_root=source_dir)
        self.assertEqual(report.n_unchecked, 0)

    def test_source_root_containment_rejects_traversal_in_sources(self) -> None:
        """Traversal keys in sources are FAILED even with source_root provided."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                manifest = {
                    "schema": _SCHEMA,
                    "sources": {
                        "../escape.bin": {"sha256": "d" * 64, "bytes": 5}
                    },
                    "files": {},
                }
                path = export_dir / "manifest.json"
                path.write_text(json.dumps(manifest), encoding="utf-8")
                report = inspect_manifest(path, source_root=source_dir)
        source_entries = [e for e in report.entries if e.scope == "sources"]
        self.assertEqual(source_entries[0].status, STATUS_FAILED)
        self.assertIn("unsafe", source_entries[0].reason)


# ---------------------------------------------------------------------------
# inspect_manifest — input non-mutation
# ---------------------------------------------------------------------------

class InspectManifestNonMutationTest(unittest.TestCase):
    """inspect_manifest does not modify the manifest file or any data files."""

    def test_manifest_file_unchanged_after_inspection(self) -> None:
        """The manifest.json file has the same bytes before and after inspection."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"data.bin": b"payload"})
            original_bytes = path.read_bytes()
            inspect_manifest(path)
            self.assertEqual(path.read_bytes(), original_bytes)

    def test_data_file_unchanged_after_inspection(self) -> None:
        """Data files are not modified during inspection."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            content = b"immutable scientific data"
            path = _write_manifest(d, {"data.bin": content})
            inspect_manifest(path)
            self.assertEqual((d / "data.bin").read_bytes(), content)

    def test_failed_entry_does_not_mutate_file(self) -> None:
        """Even when a file fails inspection, the file contents are unchanged."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"data.bin": b"original"})
            (d / "data.bin").write_bytes(b"corrupted")
            before = (d / "data.bin").read_bytes()
            inspect_manifest(path)
            self.assertEqual((d / "data.bin").read_bytes(), before)


# ---------------------------------------------------------------------------
# CLI — table and JSON output
# ---------------------------------------------------------------------------

class CLIOutputTest(unittest.TestCase):
    """CLI produces correct output format and exit codes."""

    def _run_main(self, args: list[str]) -> tuple[int, str]:
        """Run main() capturing stdout; returns (exit_code, stdout)."""
        import io
        from unittest.mock import patch
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            code = main(args)
        return code, buf.getvalue()

    def test_table_format_contains_path_and_status(self) -> None:
        """Table output includes path and status columns."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"result.bin": b"data"})
            code, output = self._run_main([str(path), "--format", "table"])
        self.assertEqual(code, 0)
        self.assertIn("result.bin", output)
        self.assertIn(STATUS_VERIFIED, output)

    def test_json_format_is_valid_json(self) -> None:
        """JSON output is parseable."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"result.bin": b"data"})
            code, output = self._run_main([str(path), "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(output)
        self.assertIn("entries", data)
        self.assertIn("counts", data)

    def test_json_entries_have_expected_fields(self) -> None:
        """Each JSON entry has path, scope, status, reason fields."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"f.bin": b"x"})
            _code, output = self._run_main([str(path), "--format", "json"])
        data = json.loads(output)
        entry = data["entries"][0]
        self.assertIn("path", entry)
        self.assertIn("scope", entry)
        self.assertIn("status", entry)
        self.assertIn("reason", entry)

    def test_json_counts_match_entries(self) -> None:
        """JSON counts are consistent with the entries list."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"a.bin": b"a", "b.bin": b"b"})
            _code, output = self._run_main([str(path), "--format", "json"])
        data = json.loads(output)
        actual_verified = sum(1 for e in data["entries"] if e["status"] == STATUS_VERIFIED)
        self.assertEqual(data["counts"]["VERIFIED"], actual_verified)

    def test_table_format_contains_counts_line(self) -> None:
        """Table output ends with a summary line of counts."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"x.bin": b"x"})
            _code, output = self._run_main([str(path), "--format", "table"])
        self.assertIn("VERIFIED=", output)
        self.assertIn("FAILED=", output)
        self.assertIn("MISSING=", output)
        self.assertIn("UNCHECKED=", output)

    def test_default_format_is_table(self) -> None:
        """When --format is omitted the output is table format, not JSON."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"x.bin": b"x"})
            _code, output = self._run_main([str(path)])
        # Table contains column headers; JSON would not
        self.assertIn("PATH", output)


# ---------------------------------------------------------------------------
# CLI — exit codes
# ---------------------------------------------------------------------------

class CLIExitCodeTest(unittest.TestCase):
    """CLI exit codes match the documented contract."""

    def _exit_code(self, args: list[str]) -> int:
        import io
        from unittest.mock import patch
        with patch("sys.stdout", io.StringIO()):
            return main(args)

    def test_exit_0_all_verified(self) -> None:
        """Exit 0 when all files pass verification."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"ok.bin": b"ok"})
            code = self._exit_code([str(path)])
        self.assertEqual(code, 0)

    def test_exit_0_with_unchecked_sources(self) -> None:
        """Exit 0 when files are VERIFIED and sources are UNCHECKED (no source-root)."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = _write_manifest(
                    export_dir,
                    files={"export.bin": b"e"},
                    sources={"runs/src.json": b"src"},
                    source_dir=source_dir,
                )
                code = self._exit_code([str(path)])
        self.assertEqual(code, 0)

    def test_exit_1_on_failed_file(self) -> None:
        """Exit 1 when a file is FAILED."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"data.bin": b"original"})
            (d / "data.bin").write_bytes(b"tampered!")
            code = self._exit_code([str(path)])
        self.assertEqual(code, 1)

    def test_exit_1_on_missing_file(self) -> None:
        """Exit 1 when a file is MISSING."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"present.bin": b"here"})
            manifest = json.loads(path.read_text())
            manifest["files"]["absent.bin"] = {"sha256": "a" * 64, "bytes": 5}
            path.write_text(json.dumps(manifest), encoding="utf-8")
            code = self._exit_code([str(path)])
        self.assertEqual(code, 1)

    def test_exit_2_manifest_not_found(self) -> None:
        """Exit 2 when the manifest file does not exist."""
        import io
        from unittest.mock import patch
        with patch("sys.stderr", io.StringIO()):
            code = self._exit_code(["/nonexistent/path/manifest.json"])
        self.assertEqual(code, 2)

    def test_exit_2_bad_schema(self) -> None:
        """Exit 2 when the manifest has an unsupported schema."""
        import io
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_text(
                json.dumps({"schema": "unknown/9.9", "files": {}}),
                encoding="utf-8",
            )
            with patch("sys.stderr", io.StringIO()):
                code = self._exit_code([str(path)])
        self.assertEqual(code, 2)

    def test_exit_2_malformed_json(self) -> None:
        """Exit 2 when the manifest is not valid JSON."""
        import io
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = d / "manifest.json"
            path.write_bytes(b"{broken json")
            with patch("sys.stderr", io.StringIO()):
                code = self._exit_code([str(path)])
        self.assertEqual(code, 2)

    def test_exit_1_mixed_verified_and_missing(self) -> None:
        """Exit 1 when at least one entry is MISSING even if others are VERIFIED."""
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            path = _write_manifest(d, {"good.bin": b"ok"})
            manifest = json.loads(path.read_text())
            manifest["files"]["gone.bin"] = {"sha256": "b" * 64, "bytes": 3}
            path.write_text(json.dumps(manifest), encoding="utf-8")
            code = self._exit_code([str(path)])
        self.assertEqual(code, 1)


# ---------------------------------------------------------------------------
# CLI — source-root flag
# ---------------------------------------------------------------------------

class CLISourceRootTest(unittest.TestCase):
    """CLI --source-root flag causes sources entries to be checked."""

    def _run_main_json(self, args: list[str]) -> tuple[int, dict]:
        import io
        from unittest.mock import patch
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            code = main(args)
        return code, json.loads(buf.getvalue())

    def test_sources_verified_with_source_root(self) -> None:
        """With --source-root, intact sources are VERIFIED in JSON output."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = _write_manifest(
                    export_dir,
                    files={"export.bin": b"e"},
                    sources={"runs/src.json": b"src content"},
                    source_dir=source_dir,
                )
                code, data = self._run_main_json(
                    [str(path), "--source-root", str(source_dir), "--format", "json"]
                )
        source_entries = [e for e in data["entries"] if e["scope"] == "sources"]
        self.assertEqual(source_entries[0]["status"], STATUS_VERIFIED)
        self.assertEqual(code, 0)

    def test_sources_unchecked_without_source_root_flag(self) -> None:
        """Without --source-root, sources are UNCHECKED in JSON output."""
        with tempfile.TemporaryDirectory() as export_tmp:
            with tempfile.TemporaryDirectory() as source_tmp:
                export_dir = Path(export_tmp)
                source_dir = Path(source_tmp)
                path = _write_manifest(
                    export_dir,
                    files={"export.bin": b"e"},
                    sources={"runs/src.json": b"src content"},
                    source_dir=source_dir,
                )
                _code, data = self._run_main_json([str(path), "--format", "json"])
        source_entries = [e for e in data["entries"] if e["scope"] == "sources"]
        self.assertEqual(source_entries[0]["status"], STATUS_UNCHECKED)


# ---------------------------------------------------------------------------
# _render_table and _render_json helpers
# ---------------------------------------------------------------------------

class RenderHelpersTest(unittest.TestCase):
    """Rendering helpers produce expected output shapes."""

    def _make_report(
        self,
        entries: list[InspectionEntry],
        n_verified: int = 0,
        n_failed: int = 0,
        n_missing: int = 0,
        n_unchecked: int = 0,
    ) -> InspectionReport:
        return InspectionReport(
            manifest_path=Path("/tmp/manifest.json"),
            schema=_SCHEMA,
            source_root=None,
            entries=entries,
            n_verified=n_verified,
            n_failed=n_failed,
            n_missing=n_missing,
            n_unchecked=n_unchecked,
        )

    def test_render_json_is_parseable(self) -> None:
        """_render_json returns valid JSON."""
        report = self._make_report([], n_verified=0)
        output = _render_json(report)
        data = json.loads(output)
        self.assertIn("entries", data)

    def test_render_json_counts_present(self) -> None:
        """_render_json includes all four status counts."""
        report = self._make_report([], n_verified=1, n_failed=2, n_missing=3, n_unchecked=4)
        data = json.loads(_render_json(report))
        self.assertEqual(data["counts"]["VERIFIED"], 1)
        self.assertEqual(data["counts"]["FAILED"], 2)
        self.assertEqual(data["counts"]["MISSING"], 3)
        self.assertEqual(data["counts"]["UNCHECKED"], 4)

    def test_render_table_includes_header(self) -> None:
        """Table output has column headers."""
        report = self._make_report([])
        table = _render_table(report)
        self.assertIn("PATH", table)
        self.assertIn("STATUS", table)
        self.assertIn("SCOPE", table)

    def test_render_json_source_root_null_when_none(self) -> None:
        """source_root appears as null in JSON when not given."""
        report = self._make_report([])
        data = json.loads(_render_json(report))
        self.assertIsNone(data["source_root"])


# ---------------------------------------------------------------------------
# OSError robustness: stat() / exists() / is_file() raise before hashing
# ---------------------------------------------------------------------------

class StatOSErrorRobustnessTest(unittest.TestCase):
    """
    Path.stat() (and exists/is_file) may raise OSError (e.g. PermissionError)
    before the SHA-256 guard is reached.  _check_entry must convert those
    into a failed FileResult so the scan continues rather than propagating.

    Regression test: blocked.bin raises PermissionError on stat() while
    good.bin is fully verified.  Both verify_manifest and inspect_manifest
    must handle the mixture without raising.
    """

    def _make_manifest_with_two_files(
        self,
    ) -> tuple[Path, tempfile.TemporaryDirectory]:  # type: ignore[type-arg]
        """Write two real files, return (manifest_path, tmpdir_ctx)."""
        tmpdir = tempfile.TemporaryDirectory()
        d = Path(tmpdir.name)

        good_data = b"hello world"
        blocked_data = b"secret payload"

        (d / "good.bin").write_bytes(good_data)
        (d / "blocked.bin").write_bytes(blocked_data)

        good_sha = hashlib.sha256(good_data).hexdigest()
        blocked_sha = hashlib.sha256(blocked_data).hexdigest()

        manifest = {
            "schema": _SCHEMA,
            "files": {
                "good.bin": {"sha256": good_sha, "bytes": len(good_data)},
                "blocked.bin": {"sha256": blocked_sha, "bytes": len(blocked_data)},
            },
        }
        manifest_path = d / "manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return manifest_path, tmpdir

    # ------------------------------------------------------------------
    # Shared helper: patch stat so it raises only for blocked.bin
    # ------------------------------------------------------------------
    def _stat_side_effect(self, real_stat, blocked_path: Path):
        """Return a callable usable as a side_effect on Path.stat."""
        def _patched_stat(self_path, *args, **kwargs):
            if Path(self_path) == blocked_path:
                raise PermissionError("Permission denied: blocked.bin")
            return real_stat(self_path, *args, **kwargs)
        return _patched_stat

    def test_verify_manifest_continues_when_stat_raises_permission_error(
        self,
    ) -> None:
        """
        verify_manifest does not raise when stat() raises PermissionError for
        one file; that file is reported as failed and good.bin is verified.
        """
        from unittest.mock import patch

        manifest_path, tmpdir = self._make_manifest_with_two_files()
        blocked_path = Path(tmpdir.name) / "blocked.bin"
        real_stat = Path.stat

        with tmpdir:
            with patch.object(
                Path,
                "stat",
                autospec=True,
                side_effect=self._stat_side_effect(real_stat, blocked_path),
            ):
                result = verify_manifest(manifest_path)

        # Must not have raised; result must be a valid IntegrityResult
        self.assertIsInstance(result, IntegrityResult)

        # Both files must have been examined
        self.assertEqual(result.checked, 2, "checked must be 2")

        # Overall result must be failed (blocked.bin could not be verified)
        self.assertFalse(result.ok, "result must be ok=False")

        # failures contains ONLY failing entries — exactly one for blocked.bin
        self.assertEqual(len(result.failures), 1, "exactly one failure expected")
        failure = result.failures[0]
        self.assertIsInstance(failure, FileResult)
        self.assertEqual(failure.path, "blocked.bin", "failure must be for blocked.bin")
        self.assertFalse(failure.ok, "failure entry must have ok=False")
        # Permission denial must be recorded; 'stat' need not appear literally
        # because exists() also calls stat() internally
        self.assertIn("Permission denied", failure.reason,
                      "failure reason must record the permission-denial detail")

    def test_inspect_manifest_continues_when_stat_raises_permission_error(
        self,
    ) -> None:
        """
        inspect_manifest does not raise when stat() raises PermissionError for
        one file; that file appears as FAILED and good.bin appears as VERIFIED.
        """
        from unittest.mock import patch

        manifest_path, tmpdir = self._make_manifest_with_two_files()
        blocked_path = Path(tmpdir.name) / "blocked.bin"
        real_stat = Path.stat

        with tmpdir:
            with patch.object(
                Path,
                "stat",
                autospec=True,
                side_effect=self._stat_side_effect(real_stat, blocked_path),
            ):
                report = inspect_manifest(manifest_path)

        self.assertIsInstance(report, InspectionReport)

        # entries contains both good and blocked (scope='files' for both)
        files_entries = {e.path: e for e in report.entries if e.scope == "files"}

        self.assertIn("good.bin", files_entries, "good.bin absent from entries")
        self.assertEqual(files_entries["good.bin"].status, STATUS_VERIFIED,
                         "good.bin must be VERIFIED")

        self.assertIn("blocked.bin", files_entries, "blocked.bin absent from entries")
        self.assertEqual(files_entries["blocked.bin"].status, STATUS_FAILED,
                         "blocked.bin must be FAILED")
        # Permission denial must be recorded in reason
        self.assertIn("Permission denied", files_entries["blocked.bin"].reason,
                      "blocked.bin reason must record the permission-denial detail")

        # Counts: 1 verified, 1 failed, 0 missing, 0 unchecked
        self.assertEqual(report.n_verified, 1, "n_verified must be 1")
        self.assertEqual(report.n_failed, 1, "n_failed must be 1")
        self.assertEqual(report.n_missing, 0, "n_missing must be 0")
        self.assertEqual(report.n_unchecked, 0, "n_unchecked must be 0")

        # Overall ok must be False (there is a failed entry)
        self.assertFalse(report.ok, "report.ok must be False")


if __name__ == "__main__":
    unittest.main()
