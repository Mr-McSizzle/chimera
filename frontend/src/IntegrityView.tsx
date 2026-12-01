/** Codex-authored UI; Kiro's original Python Inspector remains unchanged. */
import { useEffect, useRef, useState } from "react";
import { ShieldCheck, ArrowRight, RotateCcw } from "lucide-react";
import { assetURL, loadManifestDocument } from "./data";
import type { LabIndex } from "./data";
import {
  createIntegrityReport,
  integrityCounts,
  INTEGRITY_STATUSES,
  scanIntegrity,
} from "./integrity";
import type { BrowserIntegrityReport } from "./integrity";

export default function IntegrityView({
  recordings = [],
  onOpen,
}: {
  recordings?: LabIndex["recordings"];
  onOpen: (id: string) => void;
}) {
  const [report, setReport] = useState<BrowserIntegrityReport | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [canceled, setCanceled] = useState(false);
  const [filter, setFilter] = useState("ALL");
  const [scope, setScope] = useState("ALL");
  const current = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      current.current?.abort();
      current.current = null;
    },
    [],
  );
  async function run() {
    const controller = new AbortController();
    current.current?.abort();
    current.current = controller;
    setRunning(true);
    setError("");
    setCanceled(false);
    setReport(null);
    const timeout = setTimeout(
      () => controller.abort(new Error("Manifest request timed out.")),
      20000,
    );
    try {
      const { manifest, sha256 } = await loadManifestDocument({
        fresh: true,
        signal: controller.signal,
      });
      clearTimeout(timeout);
      if (controller.signal.aborted || current.current !== controller) return;
      const initial = createIntegrityReport(manifest, sha256);
      setReport(initial);
      await scanIntegrity(manifest, initial, {
        signal: controller.signal,
        onProgress: (value) => {
          if (current.current === controller) setReport(value);
        },
      });
    } catch (reason) {
      if (current.current === controller && !canceled) {
        setError(
          controller.signal.aborted
            ? "Check stopped before the manifest could be verified. Retry to check available assets."
            : String(reason),
        );
      }
    } finally {
      clearTimeout(timeout);
      if (current.current === controller) {
        setRunning(false);
        current.current = null;
      }
    }
  }
  const counts = integrityCounts(report?.entries ?? []);
  const checked = counts.VERIFIED + counts.FAILED + counts.MISSING;
  const files =
    report?.entries.filter((entry) => entry.scope === "files") ?? [];
  const sources =
    report?.entries.filter((entry) => entry.scope === "sources") ?? [];
  const shown =
    report?.entries.filter(
      (entry) =>
        (filter === "ALL" || entry.status === filter) &&
        (scope === "ALL" || entry.scope === scope),
    ) ?? [];
  return (
    <section className="integrity-view" aria-labelledby="integrity-title">
      <div className="workspace-title">
        <div>
          <span className="eyebrow">
            EXPERIMENT INTEGRITY / CLIENT-SIDE CHECK
          </span>
          <h1 id="integrity-title">Experiment Integrity</h1>
          <p>
            Inspect the bytes behind the laboratory. Checks run in this browser
            against the current export manifest.
          </p>
        </div>
        <ShieldCheck size={29} aria-hidden="true" />
      </div>
      <div className="panel integrity-intro">
        <div className="integrity-actions">
          <button className="quiet-button" disabled={running} onClick={run}>
            <RotateCcw size={14} />{" "}
            {report ? "Recheck portable assets" : "Check portable assets"}
          </button>
          {running && (
            <button
              className="quiet-button"
              onClick={() => {
                setCanceled(true);
                current.current?.abort();
              }}
            >
              Cancel check
            </button>
          )}
          <a href={assetURL("manifest.json")} download>
            Download export manifest
          </a>
        </div>
        <p>
          Each check retrieves fresh portable files and computes SHA-256 with
          Web Crypto, with at most two files in flight. Size-aware retrieval
          deadlines and at most two retries handle transient transport failures.
          Original research archives are never requested.
        </p>
        <p className="integrity-limit">
          Matching hashes establish consistency with the supplied manifest, not
          authenticated provenance, scientific validity, or reliable neural
          flight control.
        </p>
        <p className="integrity-credit">
          Kiro-authored offline Inspector · Codex-authored browser integration
          using the laboratory’s shared verifier.
        </p>
        {error && (
          <p className="integrity-error" role="alert">
            {error}
          </p>
        )}
      </div>
      {report && (
        <>
          <div
            className="integrity-counts"
            aria-label="Integrity status counts"
          >
            {INTEGRITY_STATUSES.map((status) => (
              <div
                key={status}
                className={`integrity-count status-${status.toLowerCase()}`}
              >
                <span>{status}</span>
                <strong data-testid={`integrity-${status.toLowerCase()}`}>
                  {counts[status]}
                </strong>
              </div>
            ))}
          </div>
          <div
            className="panel integrity-progress"
            role="status"
            aria-live="polite"
          >
            <strong>
              {running
                ? `Checking portable assets: ${checked} / ${files.length}`
                : canceled
                  ? "Check canceled; remaining entries are unchecked."
                  : `${counts.VERIFIED} portable assets verified; ${sources.length} original research references not checked.`}
            </strong>
            <progress
              aria-label="Portable asset verification progress"
              max={Math.max(1, files.length)}
              value={checked}
            />
            <small>
              {report.finished_at
                ? `Checked in this browser · ${report.finished_at}`
                : "Only completed byte and SHA-256 checks count as VERIFIED."}
            </small>
          </div>
          <details className="provenance integrity-provenance">
            <summary>Verification provenance & limitations</summary>
            <dl className="spec-list">
              <dt>Mode</dt>
              <dd>Client-side check; no precomputed verification results.</dd>
              <dt>Manifest SHA-256</dt>
              <dd className="hash">{report.manifest_sha256}</dd>
              <dt>Recorded exporter SHA-256</dt>
              <dd className="hash">{report.exporter_sha256}</dd>
              <dt>Report contract</dt>
              <dd>{report.schema}</dd>
              <dt>Original research</dt>
              <dd>
                UNCHECKED: unavailable to this website. Recorded source hashes
                are metadata, not proof of a remote check.
              </dd>
            </dl>
          </details>
          <div className="integrity-filters">
            <label>
              Status{" "}
              <select
                aria-label="Filter integrity status"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
              >
                <option value="ALL">All statuses</option>
                {INTEGRITY_STATUSES.map((status) => (
                  <option key={status}>{status}</option>
                ))}
              </select>
            </label>
            <label>
              Scope{" "}
              <select
                aria-label="Filter integrity scope"
                value={scope}
                onChange={(event) => setScope(event.target.value)}
              >
                <option value="ALL">All references</option>
                <option value="files">Portable assets</option>
                <option value="sources">Original research</option>
              </select>
            </label>
          </div>
          <div className="panel integrity-table-wrap">
            <table className="integrity-table">
              <caption>
                {shown.length} matching references. Expected hashes are recorded
                metadata; VERIFIED requires a completed check.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Asset / provenance</th>
                  <th scope="col">Status</th>
                  <th scope="col">Recorded SHA-256 & bytes</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((entry) => {
                  const recording =
                    entry.scope === "files"
                      ? recordings.find((record) =>
                          entry.path.startsWith(
                            record.path.slice(
                              0,
                              record.path.lastIndexOf("/") + 1,
                            ),
                          ),
                        )
                      : undefined;
                  return (
                    <tr key={entry.scope + ":" + entry.path}>
                      <td>
                        <code>{entry.path}</code>
                        <small>
                          {entry.scope === "files"
                            ? "Portable asset"
                            : "Original research reference"}
                        </small>
                        {recording && (
                          <button
                            className="integrity-experiment"
                            onClick={() => onOpen(recording.id)}
                          >
                            Open {recording.title} <ArrowRight size={12} />
                          </button>
                        )}
                      </td>
                      <td>
                        <span
                          className={`integrity-badge status-${entry.status.toLowerCase()}`}
                        >
                          {entry.status}
                        </span>
                        <small>{entry.reason}</small>
                        {entry.attempts && (
                          <small>
                            {entry.attempts.length} attempt(s) ·{" "}
                            {Math.round(
                              entry.attempts.reduce(
                                (sum, attempt) => sum + attempt.duration_ms,
                                0,
                              ),
                            )}{" "}
                            ms retrieval/check time
                          </small>
                        )}
                        {entry.checked_at && (
                          <small>Checked: {entry.checked_at}</small>
                        )}
                      </td>
                      <td>
                        <code className="hash">{entry.expected_sha256}</code>
                        <small>
                          {entry.expected_bytes.toLocaleString()} expected bytes
                        </small>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            {shown.length === 0 && <p>No references match these filters.</p>}
          </div>
        </>
      )}
    </section>
  );
}
