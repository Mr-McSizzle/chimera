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
  attempts?: IntegrityAttempt[];
}
export interface IntegrityAttempt {
  duration_ms: number;
  deadline_ms: number;
  outcome:
    | "verified"
    | "timeout"
    | "transport"
    | "missing"
    | "checksum"
    | "invalid"
    | "canceled";
  http_status?: number;
  retrieval_ms?: number;
  bytes?: number;
  sha256?: string;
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
export function retrievalDeadlineMs(bytes: number): number {
  return Math.min(120000, 20000 + Math.ceil(bytes / 65536) * 1000);
}
function retryDelay(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal?.aborted) {
      resolve();
      return;
    }
    const finish = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", finish);
      resolve();
    };
    const timer = setTimeout(finish, ms);
    signal?.addEventListener("abort", finish, { once: true });
  });
}
export async function scanIntegrity(
  manifest: Manifest,
  initial: BrowserIntegrityReport,
  options: {
    signal?: AbortSignal;
    onProgress?: (report: BrowserIntegrityReport) => void;
    timeoutMs?: number;
    retryDelayMs?: number;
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
      entries: entries.map((entry) => ({
        ...entry,
        attempts: entry.attempts?.map((attempt) => ({ ...attempt })),
      })),
    });
  async function worker() {
    while (cursor < pending.length && !options.signal?.aborted) {
      const entry = pending[cursor++];
      entry.attempts = [];
      for (
        let attempt = 0;
        attempt < 3 && !options.signal?.aborted;
        attempt++
      ) {
        const request = new AbortController();
        const deadline =
          options.timeoutMs ?? retrievalDeadlineMs(entry.expected_bytes);
        const record: IntegrityAttempt = {
          duration_ms: 0,
          deadline_ms: deadline,
          outcome: "invalid",
        };
        const start = performance.now();
        let timedOut = false,
          retryable = false;
        const cancel = () => request.abort();
        options.signal?.addEventListener("abort", cancel, { once: true });
        const timer = setTimeout(() => {
          timedOut = true;
          request.abort();
        }, deadline);
        try {
          if (!safeAssetPath(entry.path))
            throw new Error("Unsafe portable asset path; request rejected.");
          await verifiedAsset(entry.path, manifest, {
            fresh: true,
            signal: request.signal,
            onTransfer: (event) => {
              record.http_status = event.http_status;
              if (event.stage === "retrieved") {
                clearTimeout(timer);
                record.retrieval_ms = event.elapsed_ms;
                record.bytes = event.bytes;
              }
              if (event.sha256) record.sha256 = event.sha256;
            },
          });
          if (options.signal?.aborted) {
            record.outcome = "canceled";
            break;
          }
          entry.status = "VERIFIED";
          record.outcome = "verified";
          entry.reason =
            "Retrieved bytes match the recorded byte count and browser-computed SHA-256.";
        } catch (error) {
          if (options.signal?.aborted) {
            record.outcome = "canceled";
            break;
          }
          const typed =
            error instanceof AssetVerificationError ? error : undefined;
          record.outcome = timedOut
            ? "timeout"
            : typed?.kind === "fetch"
              ? "transport"
              : typed?.kind === "checksum"
                ? "checksum"
                : typed?.kind === "missing"
                  ? "missing"
                  : "invalid";
          record.http_status ??= typed?.httpStatus;
          retryable =
            timedOut ||
            (typed?.kind === "fetch" &&
              (typed.httpStatus === undefined ||
                (typed.httpStatus >= 200 && typed.httpStatus < 300) ||
                typed.httpStatus === 408 ||
                typed.httpStatus === 429 ||
                typed.httpStatus >= 500));
          entry.status = typed?.kind === "missing" ? "MISSING" : "FAILED";
          entry.reason = timedOut
            ? "Request timed out; bytes could not be verified."
            : String(error);
        } finally {
          clearTimeout(timer);
          request.abort();
          options.signal?.removeEventListener("abort", cancel);
          record.duration_ms = performance.now() - start;
          entry.attempts.push(record);
        }
        if (!retryable || attempt === 2) break;
        entry.status = "UNCHECKED";
        entry.reason =
          "Transient retrieval failure; retrying with fresh bytes (attempt " +
          (attempt + 2) +
          " of 3).";
        publish();
        await retryDelay(
          (options.retryDelayMs ?? 250) * (attempt + 1),
          options.signal,
        );
      }
      if (options.signal?.aborted) {
        entry.status = "UNCHECKED";
        entry.reason = "Check canceled before verification completed.";
        break;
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
