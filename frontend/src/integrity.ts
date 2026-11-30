/** Codex browser integration of Kiro's four-status manifest-checking contract. */
import { AssetVerificationError, verifiedAsset } from "./data";
import type { Manifest } from "./data";

export const INTEGRITY_STATUSES = [
  "VERIFIED",
  "FAILED",
  "MISSING",
  "UNCHECKED",
] as const;
export type IntegrityStatus = (typeof INTEGRITY_STATUSES)[number];
export interface IntegrityEntry {
  path: string;
  scope: "files" | "sources";
  status: IntegrityStatus;
  reason: string;
  expected_sha256: string;
  expected_bytes: number;
  checked_at?: string;
}
export interface BrowserIntegrityReport {
  schema: "chimera.browser-integrity/1.0";
  mode: "client";
  manifest_sha256: string;
  exporter_sha256: string;
  started_at: string;
  finished_at?: string;
  entries: IntegrityEntry[];
}
export function createIntegrityReport(
  manifest: Manifest,
  digest: string,
): BrowserIntegrityReport {
  return {
    schema: "chimera.browser-integrity/1.0",
    mode: "client",
    manifest_sha256: digest,
    exporter_sha256: manifest.exporter_sha256,
    started_at: new Date().toISOString(),
    entries: (["files", "sources"] as const).flatMap((scope) =>
      Object.entries(manifest[scope]).map(([path, ref]) => ({
        path,
        scope,
        status: "UNCHECKED" as const,
        expected_sha256: ref.sha256,
        expected_bytes: ref.bytes,
        reason:
          scope === "sources"
            ? "Original research reference unavailable to this website; not requested."
            : "Not checked in this browser scan.",
      })),
    ),
  };
}
export function integrityCounts(
  entries: IntegrityEntry[],
): Record<IntegrityStatus, number> {
  const counts = { VERIFIED: 0, FAILED: 0, MISSING: 0, UNCHECKED: 0 };
  for (const entry of entries) counts[entry.status]++;
  return counts;
}
function safeAssetPath(path: string): boolean {
  // Portable export names need no escapes, query strings, drive or URL syntax.
  return (
    /^[A-Za-z0-9_./-]+$/.test(path) &&
    !path.startsWith("/") &&
    path
      .split("/")
      .every((part) => part !== ".." && part !== "." && part !== "")
  );
}
export async function scanIntegrity(
  manifest: Manifest,
  initial: BrowserIntegrityReport,
  options: {
    signal?: AbortSignal;
    onProgress?: (report: BrowserIntegrityReport) => void;
    timeoutMs?: number;
  } = {},
): Promise<BrowserIntegrityReport> {
  // Rebuild from this manifest; never inherit a prior scan's positive statuses.
  const report = createIntegrityReport(manifest, initial.manifest_sha256);
  const entries = report.entries;
  const pending = entries.filter((entry) => entry.scope === "files");
  let cursor = 0;
  const publish = () =>
    options.onProgress?.({
      ...report,
      entries: entries.map((entry) => ({ ...entry })),
    });
  async function worker() {
    while (cursor < pending.length && !options.signal?.aborted) {
      const entry = pending[cursor++];
      const request = new AbortController();
      let timedOut = false;
      const cancel = () => request.abort();
      options.signal?.addEventListener("abort", cancel, { once: true });
      const timer = setTimeout(() => {
        timedOut = true;
        request.abort();
      }, options.timeoutMs ?? 20000);
      try {
        if (!safeAssetPath(entry.path))
          throw new Error("Unsafe portable asset path; request rejected.");
        await verifiedAsset(entry.path, manifest, {
          fresh: true,
          signal: request.signal,
        });
        if (options.signal?.aborted) break;
        entry.status = "VERIFIED";
        entry.reason =
          "Retrieved bytes match the recorded byte count and browser-computed SHA-256.";
      } catch (error) {
        if (options.signal?.aborted) break;
        entry.status =
          error instanceof AssetVerificationError && error.kind === "missing"
            ? "MISSING"
            : "FAILED";
        entry.reason = timedOut
          ? "Request timed out; bytes could not be verified."
          : String(error);
      } finally {
        clearTimeout(timer);
        options.signal?.removeEventListener("abort", cancel);
      }
      entry.checked_at = new Date().toISOString();
      publish();
    }
  }
  // Two in-flight assets maximum, including downloads and digest computation.
  await Promise.all([worker(), worker()]);
  if (!options.signal?.aborted) report.finished_at = new Date().toISOString();
  publish();
  return report;
}
