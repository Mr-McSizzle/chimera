# Experiment Integrity Inspector

The Experiment Integrity Inspector extends the existing `verify_manifest` verifier into a command-line tool and importable API for inspecting `chimera.lab-export/1.0` manifests.  It is standard-library-only and never modifies any file it reads.

---

## What it does and what it does not prove

**SHA-256 verification proves that bytes in a file agree with a recorded hash in a supplied manifest.**  It does not:

- Authenticate the provenance of the manifest itself (a corrupt or forged manifest produces matching hashes for corrupt or forged files).
- Validate biological correctness of neural activity data, flight control parameters, or neuroscience measurements.
- Certify that simulation outputs reflect real drone flight or real insect physiology.
- Confirm that CHIMERA results are reproducible across platforms or software versions.

Use this tool to detect accidental file corruption or truncation during export, storage, or transfer.  For scientific claims, consult the [scientific provenance guidelines](../.kiro/steering/scientific-provenance.md) and the full reproducibility package.

---

## Manifest structure

A `chimera.lab-export/1.0` manifest has two distinct entry sections:

| Section | Description |
|---------|-------------|
| `files` | Paths relative to the manifest's directory (export files, present locally). |
| `sources` | Paths relative to the **original project root** (simulation run outputs, not present in the export). |

The real public export at `frontend/public/data/manifest.json` has **41 files** entries and **47 sources** entries.

---

## Statuses

| Status | Meaning |
|--------|---------|
| `VERIFIED` | File exists, byte count matches, SHA-256 matches. |
| `FAILED` | File exists but byte count or SHA-256 does not match, or the reference is structurally invalid (malformed sha256/bytes, unsafe path, symlink escape). |
| `MISSING` | File listed in the manifest does not exist at the expected path. |
| `UNCHECKED` | Entry refers to the original project root (`sources` section) and no `--source-root` was supplied.  The file has not been checked.  It is **not** presented as VERIFIED. |

`FAILED` and `MISSING` entries indicate a problem.  `UNCHECKED` is an honest annotation that a check was not attempted.

---

## Exit codes

| Code | Condition |
|------|-----------|
| `0` | All checked entries are `VERIFIED`; any `UNCHECKED` entries were not attempted but are not failures. |
| `1` | One or more entries are `FAILED` or `MISSING`. |
| `2` | Structural error: manifest not found, not valid JSON, missing required fields, or unsupported schema version. |

A clean exit with unchecked sources does **not** mean sources were verified — it means they were skipped.  Pass `--source-root` to actually check them.

---

## CLI usage

```
python tools/experiment_integrity.py MANIFEST [--source-root ROOT] [--format table|json]
```

**Arguments**

| Argument | Description |
|----------|-------------|
| `MANIFEST` | Path to `manifest.json`. |
| `--source-root ROOT` | Optional. Path to the original project root. Enables checking `sources` entries. Without this flag, sources are labelled `UNCHECKED`. |
| `--format table\|json` | Output format. Default: `table`. |

### Check export files only (sources labelled UNCHECKED)

```bash
python tools/experiment_integrity.py frontend/public/data/manifest.json
```

Expected output for the authentic public export (41 available files, 47 original-source references):

```
VERIFIED=41  FAILED=0  MISSING=0  UNCHECKED=47
```

Exit code: `0`

### Check export files and original sources

```bash
python tools/experiment_integrity.py frontend/public/data/manifest.json \
    --source-root /path/to/chimera-project
```

When the project root is available and all sources match:

```
VERIFIED=88  FAILED=0  MISSING=0  UNCHECKED=0
```

Exit code: `0`

### JSON output

```bash
python tools/experiment_integrity.py frontend/public/data/manifest.json --format json
```

```json
{
  "manifest_path": "...",
  "schema": "chimera.lab-export/1.0",
  "source_root": null,
  "counts": {
    "VERIFIED": 41,
    "FAILED": 0,
    "MISSING": 0,
    "UNCHECKED": 47
  },
  "entries": [
    {
      "path": "collision/recording.json",
      "scope": "files",
      "status": "VERIFIED",
      "reason": ""
    },
    ...
  ]
}
```

---

## Python API

```python
from pathlib import Path
from tools.experiment_integrity import inspect_manifest, verify_manifest

# Inspection API — reports all entries with per-entry status
report = inspect_manifest(
    Path("frontend/public/data/manifest.json"),
    source_root=None,          # omit to leave sources UNCHECKED
)
print(f"verified={report.n_verified} failed={report.n_failed} "
      f"missing={report.n_missing} unchecked={report.n_unchecked}")
for entry in report.entries:
    if entry.status != "VERIFIED":
        print(entry.status, entry.path, entry.reason)

# Original verify_manifest API — unchanged, checks only 'files' section
result = verify_manifest(Path("frontend/public/data/manifest.json"))
if not result.ok:
    for failure in result.failures:
        print(failure.path, failure.reason)
```

### Key types

**`InspectionEntry`** (frozen dataclass)

| Field | Type | Description |
|-------|------|-------------|
| `path` | `str` | Key as it appears in the manifest. |
| `scope` | `str` | `'files'` or `'sources'`. |
| `status` | `str` | `VERIFIED`, `FAILED`, `MISSING`, or `UNCHECKED`. |
| `reason` | `str` | Explanation; empty for `VERIFIED`. |

**`InspectionReport`** (frozen dataclass)

| Field | Type | Description |
|-------|------|-------------|
| `manifest_path` | `Path` | Absolute path to the manifest. |
| `schema` | `str` | Schema string from the manifest. |
| `source_root` | `Path \| None` | Resolved project root, or `None`. |
| `entries` | `list[InspectionEntry]` | All entries: files first, then sources. |
| `n_verified` | `int` | Count of `VERIFIED` entries. |
| `n_failed` | `int` | Count of `FAILED` entries. |
| `n_missing` | `int` | Count of `MISSING` entries. |
| `n_unchecked` | `int` | Count of `UNCHECKED` entries. |
| `ok` | `bool` | `True` iff `n_failed == 0` and `n_missing == 0`. |

---

## Safety checks

The inspector rejects the following without touching the filesystem:

- Absolute POSIX paths (`/etc/passwd`)
- Windows drive-letter paths (`C:/Windows/...`)
- UNC and network paths (`//server/share/...`)
- Path traversal components (`../secret`)
- Symlink or directory-junction escapes (resolved path leaves the root directory)
- Structurally malformed references (missing/wrong `sha256`, missing/negative/boolean `bytes`)

These checks apply equally to both `files` and `sources` entries.

---

## Limitations

- **No network access**: The tool is entirely local and offline.
- **No repair**: It never modifies files, manifests, or hashes.
- **No inference**: It makes no claim about data quality, biological validity, or simulation accuracy.
- **Platform floating-point**: SHA-256 is deterministic; PyBullet simulation outputs may differ across platforms by small floating-point amounts, which is a separate concern from file integrity.
- **Manifest authenticity**: A validly-structured manifest with correct hashes for corrupt data will appear VERIFIED.  The tool checks consistency, not provenance.
- **`UNCHECKED` is not `VERIFIED`**: Omitting `--source-root` produces an honest `UNCHECKED` label, not a false `VERIFIED`.  The count of 47 `UNCHECKED` sources in the public export is expected and correct behavior.
- **Unreadable files**: If a file exists but cannot be read (e.g. permission denied), that entry is reported as `FAILED` with an explanatory reason.  Inspection continues for all remaining entries.  A manifest-level `OSError` (e.g. the manifest itself is unreadable after parsing) causes the CLI to print a concise error to stderr and exit with code `2`.

---

## Running the tests

```bash
python -m unittest tests.backend.test_experiment_integrity -v
```

The test suite uses only synthetic temporary byte files.  No scientific artifacts, neural measurements, or simulation outputs are read or modified.
