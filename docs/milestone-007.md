# Milestone 007 — Release preparation and verification

Verified November 30, 2026, India Standard Time.

## Outcome

The authentic laboratory is locally verified and packaged for owner-controlled
release. Production hosting configuration, public-source preparation,
reproduction instructions and submission materials are implemented.
The public application URL, implementation publication and video remain pending.
No commit, push, upload, hosting deployment or Devpost submission was performed.

The public repository exists at https://github.com/Mr-McSizzle/chimera.
At audit, `git ls-remote --heads origin` showed only the initial remote commit
`de17e6a`. The local branch is `codex/milestone-001`, based on
`8a7240312995e111f5b796721deeaa17536ef6ab`, with uncommitted subsequent work.
The existing public repository does not yet establish release of this
implementation.

## Preservation and release audit

The initial checkpoint is
`/home/krish/chimera-checkpoints/milestone-007-before-20261129T203537Z`.
It contains a source archive, verified Git history bundle and preservation
hashes. All 596 checkpointed research files remain present and byte-identical.
This includes previous negative findings and protocol records. Existing flight,
controller, neural inference and recurrent intervention source is unchanged
by 007.

Kiro's six tracked specification and steering files remain included.
Only an additive release-status section was added to its task document.
Its original implementation report and 39 mock tests remain available.
[Contribution evidence](kiro-contributions.md) separates original Kiro work,
owner-reported network issues and later Codex extensions.

Gitleaks 8.30.1 scanned all five local history commits and the staged source
candidates with redacted reporting. Both scans found zero matches.
This is a measured scanner result, not a guarantee that automated review
finds every possible sensitive datum. Environments, model caches, raw runs,
large matrices, build directories, host credentials/link files and local
environment files are excluded from release candidates.

The official Flyvis software MIT notice, project observation notice and browser
dependency notices are retained. The inspected pretrained archive had no
standalone terms document. We make no additional weight-redistribution claim
and distribute no weights. See [THIRD_PARTY](../THIRD_PARTY.md).

## Production changes

- Split React, charts, Three.js and scene support through Vite/Rolldown.
  Largest JavaScript chunk is 384.84 kB, down from the previous approximately
  955 kB scene chunk. The final build has no chunk-size warnings.
- Preserve fragment navigation while making browser Back and refresh work.
- Add Netlify build configuration, security policy and cache headers.
- Verify the entire portable dataset automatically before builds.
- Normalize descriptive workstation paths in public JSON. Original source
  hashes and all scientific numeric fields remain unchanged.
- Add configurable export source locations for fresh research runs.
- Add reviewable source/site archives with exact-file checksum verification.
- Provide scientific overview, concise README, reproduction instructions,
  contribution evidence, release guide, demo script and submission checklist.

Four public JSON assets and their manifest changed for portable metadata.
All other images, spatial arrays and scientific numeric fields are identical
to the preserved 006 export. All 47 original source references verify.
A complete re-export through the explicit source-layout CLI produced all 42
files byte-identical to the included dataset: 41 assets plus their manifest.

## Actual tests

| Suite | Result | Measured duration |
| --- | --- | ---: |
| Physics, contracts and release tools | 89 passed, zero skipped or failed | 22.656 s |
| Genuine pretrained Flyvis | 14 passed, zero skipped or failed | 99.177 s |
| Frontend unit tests | 11 passed | 2.62 s |
| Chromium production-header tests | 8 passed | 18.8 s |
| Total | 122 passed, zero failures | Separate processes; durations are not a serial total |

The full 115-test baseline is retained. New tests cover path normalization,
configurable layouts, source exclusions, archive verification/corruption,
protected output destinations, direct routes, refresh, browser history,
keyboard timeline controls, production headers and missing assets.

Chromium tests also cover synchronized scrubbing, real camera and spatial
fields, condition/population selection, failure findings, playback, mobile
layout and the absence of a fictitious live run button.
An initial added-test failure came from checking a fragment-only navigation
for an HTTP response. It was corrected to check an actual page refresh.
The final complete browser run passed all eight tests.

Commands from the repository root:

```bash
.venv/bin/python -B -m unittest discover -s tests -v
FLYVIS_ROOT_DIR="$PWD/runs/neural/flyvis-data" \
  .venv-flyvis/bin/python -B -m unittest discover -s tests/neural -v
cd frontend
npm run build
npm test
npm run test:e2e
```

Evidence logs and measurements are under
`runs/releases/verification-007/`. These generated local verification
artifacts remain ignored by Git.

## Clean-install validation

A separate source copy and new Python 3.12 virtual environment successfully
installed the exact physics requirements. Build-tool setup took 3.15 s and
runtime installation 156.73 s. Installation used a cached locally compiled
PyBullet wheel; cold compilation may take longer.

After copying the final source/tests, the clean environment ran 89 tests:
86 passed and three explicitly skipped because original ignored research
archives were absent. Test duration was 37.422 s. Those same three checks
passed in the original checkout. Fresh source validation exercises genuine
physics in addition to portable contracts.

A separate frontend directory with no node_modules ran `npm ci` in
10.58 s, the production build in 7.25 s including TypeScript/data checks,
and all 11 tests in 3.16 s external wall time.
The original source/build and compact dataset were used without any Python
service. No new full Flyvis environment or weight download was attempted;
the existing isolated environment passed `pip check` and all 14 real model tests.

The physics environment's `pip check` retains six omitted upstream research
dependencies and the upstream setuptools >=84.1 metadata mismatch with the
tested 80.9.0. These are documented runtime-profile limitations, not silently
resolved by mixing neural dependencies into the physics environment.
[Reproducibility](reproducibility.md) gives both environment paths and exact
experiment commands.

## Browser measurements

A local Chromium 159.0.8154.6 run using software SwiftShader measured:

| Measurement | Value |
| --- | ---: |
| Ready for real camera and neural field | 1,537 ms |
| JavaScript heap sample | 24,500,000 bytes |
| Encoded resource-body sample | 7,015,610 bytes |
| Median animation-frame interval, 55 samples | 33.3 ms |
| 95th percentile animation-frame interval | 50.0 ms |
| Playback wall interval | 2.658 s |
| Corresponding simulation-clock advance | 2.650 s |
| Page errors | 0 |

These are local measurements, not public-network loading guarantees or
real-time neural computation. Peak RSS during the separate Flyvis test
process was 1,392,548 KiB. It is a lifetime high-water mark for that suite.
The earlier measured experiment inference costs remain unchanged.

A separate Windows HTTP client reached the WSL production-header server,
received status 200 and verified the content security policy. This provides
a second local execution environment, not an external deployment check.
The overview and surgery screenshots were visually inspected.

## Prepared artifacts and remaining owner work

Final local packages are under `runs/releases/milestone-007/`:

- `chimera-source.zip` — source, tests, complete .kiro, portable data and notices.
- `chimera-website.zip` — static build with index.html at its root.
- Source/website manifests and an inspectable candidate source tree.
- Redacted source-scan report and explicit pending-publication status.

Use `python3 tools/release.py verify --output-dir runs/releases/milestone-007`
to check every archived file. Exact package sizes and digests are recorded in
the adjacent `archive-checksums.json`. The archive manifests describe the
uncommitted working-tree release; they do not invent a published commit.

The owner must review and commit/push the implementation, authorize static
hosting, deploy and test the actual public URL, record/upload the video,
and complete Devpost. [Release instructions](release.md) and the
[submission checklist](submission/checklist.md) provide the sequence.
The [demo script](submission/demo-script.md) targets 2:45 and the
[Devpost draft](submission/devpost-draft.md) retains pending URL fields.

## Scientific and release decision

Local production, preservation, reproducibility and packaging checks pass.
The public release/submission gate remains pending external publication and
owner acceptance. No public application URL has been invented.

Neural looming gates and the camera perception gate remain failed.
The geometry oracle remains explicitly privileged. Genuine Neural Surgery
establishes computational model effects, with no flight-control or biological
behavior claim. The browser continues to expose the limitations and the
original protocol discrepancy.
