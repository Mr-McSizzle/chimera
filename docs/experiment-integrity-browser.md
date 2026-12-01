# Browser Experiment Integrity

The **Experiment Integrity** view at `#integrity` checks the actual portable
CHIMERA data retrieved by the browser. Choose **Check portable assets**, or
**Recheck portable assets** for a new scan. The view also works when the replay
index or selected recording cannot load.

Native Windows Kiro CLI 3.7.1 authored the [offline Python Inspector](experiment-integrity-inspector.md),
its tests and documentation in commit `60335e3cb921daa44bdb87f8b1b40c98f963c2a8`.
[PR #2](https://github.com/Mr-McSizzle/chimera/pull/2) preserved that commit through
merge commit `811092c32ea0fe26a8b11b39e6097ee5d78c236a`.
**Codex authored this browser integration of Kiro's manifest and status contract.**
Python is not executed in the browser. The integration reuses CHIMERA's existing
`verifiedAsset()` Web Crypto implementation; the three Kiro-authored files are
unchanged.

## What is actually checked

Each scan fetches `data/manifest.json` with `cache: no-store`, validates its
`chimera.lab-export/1.0` structure and hashes the received manifest bytes. Each
portable file is then fetched with `cache: no-store` and checked against its
recorded byte count and SHA-256 using `crypto.subtle.digest`. Scans bypass the
replay's in-memory cache; normal replay keeps its caching behavior. The cache key
also includes expected byte count so a changed size cannot reuse an old success.

At most two assets are being downloaded/hashed by a scan at once. Each retrieval
gets 20 seconds plus one second per started 64 KiB of expected data, capped at
120 seconds. This starts after the application queue and includes browser
scheduling, headers and body delivery. It ends before CPU hashing. Transient
transport failures, retrieval timeouts, HTTP 408/429 and 5xx responses get at most
two retries with fresh bytes, with 250/500 ms backoffs. Missing assets, access
denials and checksum mismatches are terminal and are not retried. Cancellation
also stops retries and leaves incomplete checks `UNCHECKED`.
Progress is incremental; navigating away aborts pending scan requests. A reload
does not restore previous positive results. Manifest changes start a new report.
Unsafe portable paths are rejected before requesting them.

| Status | Meaning |
| --- | --- |
| `VERIFIED` | Retrieved bytes matched both expected size and browser-computed SHA-256. |
| `FAILED` | A mismatch, access/network error, timeout or unsafe path prevented verification. A network failure alone does not prove corruption. |
| `MISSING` | Retrieval returned HTTP 404 or 410. HTTP 200 with wrong bytes is `FAILED`. |
| `UNCHECKED` | A portable check was not completed, or the entry references unavailable original research. |

The included dataset has **41 portable assets** totaling **14,002,421 bytes** and
**47 original-source references**. The latter are always `UNCHECKED` in this view
and are never requested. Their expected hashes are provenance metadata; a local
offline check of those originals is not presented as remote verification.

The view displays the actual manifest digest, recorded exporter digest, expected
asset hashes/byte counts, check reasons and wall-clock timestamps. Experiment
links use the available verified replay index. If that index is unavailable,
checking the other portable assets still works. No fabricated substitute
recording, image or neural output is generated.

`chimera.browser-integrity/1.0` is an in-memory report contract with `mode: client`,
manifest/exporter digests, start/finish wall-clock times and scoped entries. These
timestamps describe file verification, not simulated time or inference latency.
No new research dataset or precomputed verification report is distributed.
Optional per-entry attempt diagnostics retain measured duration, retrieval
deadline, HTTP status when received, received byte count, computed hash when
available and failure category. Prior failed attempts remain visible in the
report even if a later attempt succeeds. Progress snapshots do not share mutable
attempt arrays. See the [reliability investigation](integrity-reliability.md).

## Limits

Matching checksums establishes consistency with the supplied manifest. It does
not authenticate that manifest, validate biological findings, re-run Flyvis,
verify model weights, establish a reliable safety detector, or prove neural
control of flight. Browser fetch/cache behavior remains subject to its network
stack and any service infrastructure; `no-store` requests and fresh digest
computation do not constitute independent attestation of the server.

## Reproduce and test

Use the existing Node requirement (22.12+) and pinned package lock:

```sh
cd frontend
npm ci
npm test
npm run build
npm run test:e2e
```

For manual review, run `npm run preview -- --port 4173` and open
`http://localhost:4173/#integrity`. Chromium tests normally use port 4174; the
recorded integration validation uses an external configuration on port 4176 to
avoid disturbing existing local servers.

The frontend tests retain the original 11 unit and eight browser tests. New
coverage checks real browser SHA-256, all 41 actual portable assets, missing and
corrupt bytes, unavailable sources, HTTP/network errors, unsafe paths, bounded
concurrency, timeout/cancellation, cache bypass, recovery, provenance, experiment
navigation, mobile layout and access despite a missing replay index. Corrupt
responses used in tests are synthetic intercepts; preserved files are not edited.

The original 89 physics/contracts tests require their original raw artifacts for
three source-comparison cases. An isolated checkout without those artifacts
honestly skips them; run that suite in the existing research checkout to exercise
all 89. The separate 91-test Kiro Inspector module does not need raw research.
Flyvis integration uses its existing isolated environment and pretrained weights.
No new Python or JavaScript dependency is introduced here.

## Captured production-build views

These screenshots are actual Playwright captures of the local production build,
with live checks against the included authentic export. The mobile image shows
recovery to 41 verified assets after a separate missing-index test response was
removed. No scientific assets were changed for the screenshots.

![Desktop Inspector with 41 verified assets and 47 unchecked references](images/experiment-integrity-desktop.png)

![Mobile Inspector after a fresh successful recheck](images/experiment-integrity-mobile.png)
