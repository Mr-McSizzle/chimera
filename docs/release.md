# Source and static-site release

## Prepared state and owner actions

The laboratory can be distributed as a static site. The source repository
`https://github.com/Mr-McSizzle/chimera` is already public. At audit its remote
main branch contained the initial commit `de17e6a`, while the working
implementation was local. Publishing the actual implementation remains an
owner action.

The task explicitly reserves commits, pushes, uploads, video publication and
Devpost submission for the owner. No hosting project or credential was linked
in the inspected checkout. The prepared artifacts contain no invented public
application or video URL.

## Source review and commit plan

An external source/history checkpoint was created before release changes at
`/home/krish/chimera-checkpoints/milestone-007-before-20261129T203537Z`.
It includes uncommitted work, the compact data package, a verified Git bundle
and research-file preservation hashes.

Review three logical change groups before committing.

1. Research milestones 004A, 004A-R, 004B and 005, including their protocols,
   tests and real-physics interface changes.
2. Milestone 006 laboratory, exporter, compact observations, licenses and tests.
3. Milestone 007 privacy normalization, safe chunking, deployment configuration,
   release tools, scientific documentation and submission materials.

Some files span groups. Use interactive staging when separating them, or create
one reviewed scientific-system checkpoint followed by the release changes.
Keep existing public history. A reviewed branch and pull request can integrate
the implementation into main without a force push.

The source manifest lists every candidate file and content hash. Virtual
environments, raw runs, weights, caches, frontend dependency/build directories
and local host link files are excluded. Historical workspace examples in
documentation remain descriptive. Browser data uses portable provenance paths.

## Prepare artifacts locally

Build and test the frontend first. Then run the release preparation from the
repository root.

```bash
python3 tools/release.py prepare \
  --output-dir runs/releases/milestone-007 \
  --scanner /path/to/gitleaks
python3 tools/release.py verify --output-dir runs/releases/milestone-007
```

Use a new output directory. Preparation writes `chimera-source.zip`,
`chimera-website.zip`, source/website manifests, an inspectable source tree
and a redacted secret-scan report. The command performs local packaging.
If no scanner is supplied it records NOT_RUN. An unscanned package should be
reviewed before publication.

Git history was scanned separately with Gitleaks using all branches.
Any potential finding requires examination before release. Check the final
verification report for measured scan results.

## Netlify deployment

The root `netlify.toml` configures frontend build, publish directory and
tested Node version. `frontend/public/_headers` applies content-type,
referrer and capability restrictions plus the tested content security policy.
Hashed JavaScript/CSS assets use long-lived immutable caching. Data, manifest
and HTML paths revalidate on deployment.

After the source and account review, choose a free static hosting plan. Import
the public implementation branch and use the repository's Netlify configuration,
or upload the prepared website archive through the host's manual deployment
workflow. Keep `index.html` at the archive root.

[Netlify configuration reference](https://docs.netlify.com/build/configure-builds/file-based-configuration/)

All routes use URL fragments. Supported entry points include `/#embodiment`,
`/#surgery`, `/#experiments` and `/#findings`. Refreshing those URLs loads
the root static document. Missing data files return an error and the laboratory
shows its missing-data state.

The site uses relative asset URLs. It has no dependency on the developer's
Python processes or workstation paths. Static exploration requires no model
download or authenticated application account.

## Public acceptance check

After owner publication, verify a clean browser session on the actual HTTPS
address and a second device or environment.

- Confirm the default recording, 3D scene, camera image and measured fields load.
- Open each fragment route directly, refresh, and exercise browser Back.
- Play, pause, scrub and use timeline keyboard arrows.
- Select sham, restoration and T5 observations.
- Read the failed research findings and source manifest.
- Check response caching and all required data requests.
- Preserve the actual public URL and release commit in the submission.

A local production-header test server is available with
`node scripts/serve-release.mjs` from `frontend/`. It uses the same
static header rules on port 4174. It verifies production policy locally and
does not establish public deployment.

Keep the public source, data and site available during judging. The owner should
monitor hosting account limits without adding a paid dependency to the app.
