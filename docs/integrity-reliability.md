# Integrity retrieval reliability investigation

This is a Codex-authored frontend correction. Kiro's original Python Inspector,
its tests and attribution are unchanged. No scientific asset or recorded hash
is changed, and there is no dependency on a local research environment.

## Evidence before changing the implementation

Production merge `14cd14781f068afde878c9fc43881231331ee4d7` failed a repeat-scan
browser check: the first scan verified all 41 portable assets; a second scan
verified 39. The two failed files were
`surgery-drone_camera/intervened-spatial.f32` and
`surgery-drone_camera/intervened_repeat-spatial.f32`, each 1,522,752 bytes.
Both received HTTP 200 headers from Netlify, then their incomplete bodies were
aborted by the application at its fixed 20-second deadline. No checksum mismatch
was established.

A separate Chromium script, outside Playwright Test and without tracing,
reproduced transport timeouts: 37 verified / 4 failed / 47 unchecked after
111.261 seconds. CDP recorded HTTP/2, prompt 200 headers for the named files
(approximately 0.36 and 0.81 seconds), no disk cache or service worker reuse,
and body reads aborted at approximately 20 seconds. This was not exclusively a
test-runner/tracing artifact. The diagnostic script's later navigation used a
same-fragment `goto` rather than a true reload and could not start its next scan;
that harness error is not counted as a second application failure.

Six direct downloads (three per named file) all returned the expected size and
SHA-256; elapsed times ranged from 3.703 to 11.594 seconds. Responses included
Netlify request identifiers, content length, ETag and cache-status headers.
The files are byte-identical according to their recorded hashes:
`a5ae53a314dc437709828982a6c502098dffc0649ebb9f9d7fe6793e9f1b4af0`.
CDN cache hits still supplied actual bytes; browser verification requests used
`no-store`, not conditional 304 responses or cached verification status.

In a controlled Chromium transfer limited to 65,536 bytes/second, the old
20-second budget aborted a named file at 20.001 seconds. Allowing a bounded
45-second transfer completed in 23.630 seconds, with HTTP 200 and the correct
1,522,752-byte SHA-256. A fixed timeout unrelated to file size rejects otherwise
valid slow transfers.

## Diagnosis and limits of the finding

The confirmed frontend failure mechanism is an unconditional 20-second
retrieval/hash budget and no bounded recovery for transient transport failures.
The timer starts inside a worker: it does not include the pending application
queue, but does include browser scheduling and the complete body read. The
named requests reached Netlify with little send delay, so worker queue waiting
or an HTTP/1 connection-slot limit did not explain these captured failures.
Hashing had not started on the failed bodies. Cancellation/cleanup inspection
did not identify surviving prior-scan controllers as the trigger.

The precise origin of the intermittent HTTP/2 body delay within Chromium,
WSL, the network path or the CDN remains unresolved. These measurements do not
establish a Netlify outage or corrupted export. The correction addresses the
frontend's brittle transport policy; it does not claim to repair or diagnose an
upstream infrastructure defect conclusively.

## Minimal correction

- Size-aware retrieval deadline: `min(120000, 20000 + ceil(bytes/65536)*1000)` ms.
  The named files get 44 seconds. The budget ends when their complete body is
  available; the actual SHA-256 operation is still required afterward.
- At most two workers and three attempts per file. Retry only retrieval timeout,
  transport rejection, HTTP 408/429 or 5xx; use 250/500 ms backoffs. Fresh requests
  continue to bypass replay's in-memory cache and request `no-store`.
- Each attempt gets a new controller. Timers/listeners are removed, the prior
  request is aborted/closed and error response bodies are canceled before retry.
  Cancellation stops active requests and backoff immediately.
- Never retry or hide corruption, missing files or access denial. A verified
  result requires the complete actual bytes to match both size and SHA-256.
  Exhausted recovery is `FAILED`; unattempted/canceled checks are `UNCHECKED`.
- Retain attempt timings, failure types, HTTP status and computed hashes, with
  immutable progress snapshots. Preserve successful checks of other files.

These are finite budgets, not a bandwidth or availability guarantee. Prolonged
outages or slower-than-budget transfers must remain visible failures. The
47 unavailable original research references are never requested or promoted.

## Reproduce validation

From `frontend`, use the pinned dependencies:

```sh
npm ci
npm test
npm run build
npm run test:e2e
```

`e2e/integrity-reliability.spec.ts` adds five consecutive fresh full scans
(including true reload), a CDP-controlled 131,072-byte/second full scan,
cancellation of two active requests and recovery, and bounded transient timeout
recovery. It attaches actual retrieval durations and browser-computed hashes.
The original browser tests still enforce corruption, missing assets, source
labels, desktop/mobile layout, camera synchronization, Neural Surgery, replay
and experiment comparisons. Network interception is used only for labeled
failure controls and never changes preserved files.

Unit tests enforce attempt caps, no retry for checksum/404/403, controller
cleanup, cancellation during backoff, preservation of prior attempt evidence,
and actual hashing after retrieval completes. Relevant Python contracts and
the unchanged Kiro Inspector are checked separately. Raw archives are not
copied into the frontend checkout. Local pass results alone do not establish
deployment-context reliability: the PR's actual Netlify preview must also be
exercised before this change is recommended for production.
