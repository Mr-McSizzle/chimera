import { afterEach, describe, expect, it, vi } from "vitest";
import { webcrypto, createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import {
  AssetVerificationError,
  loadManifestDocument,
  verifiedAsset,
} from "./data";
import type { Manifest } from "./data";
import {
  createIntegrityReport,
  integrityCounts,
  scanIntegrity,
  retrievalDeadlineMs,
} from "./integrity";

const bytes = new Uint8Array([1, 2, 3]);
const ref = {
  sha256: createHash("sha256").update(bytes).digest("hex"),
  bytes: 3,
};
const fixture = (
  files: Manifest["files"] = { "asset.bin": ref },
): Manifest => ({
  schema: "chimera.lab-export/1.0",
  files,
  sources: { "runs/private.npz": ref },
  exporter_sha256: "0".repeat(64),
});
const response = () => new Response(bytes);
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
function setup(fetcher = vi.fn().mockImplementation(async () => response())) {
  vi.stubGlobal("crypto", webcrypto);
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
async function scan(manifest = fixture()) {
  return scanIntegrity(
    manifest,
    createIntegrityReport(manifest, "manifest-digest"),
  );
}
describe("fresh browser integrity contract", () => {
  it("uses a capped size-aware retrieval budget", () => {
    expect(retrievalDeadlineMs(0)).toBe(20000);
    expect(retrievalDeadlineMs(1522752)).toBe(44000);
    expect(retrievalDeadlineMs(1000000000)).toBe(120000);
  });
  it("recovers a transient failure only after fresh bytes are hashed, retaining attempt evidence", async () => {
    const fetcher = setup(
      vi
        .fn()
        .mockRejectedValueOnce(new Error("controlled transport failure"))
        .mockImplementation(async () => response()),
    );
    const manifest = fixture(),
      snapshots: ReturnType<typeof createIntegrityReport>[] = [];
    const report = await scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      { retryDelayMs: 0, onProgress: (value) => snapshots.push(value) },
    );
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(report.entries[0].status).toBe("VERIFIED");
    expect(
      report.entries[0].attempts?.map((attempt) => attempt.outcome),
    ).toEqual(["transport", "verified"]);
    expect(report.entries[0].attempts?.[1]).toMatchObject({
      bytes: 3,
      sha256: ref.sha256,
      http_status: 200,
    });
    expect(snapshots[0].entries[0].attempts).toHaveLength(1);
    expect(report.entries[1].status).toBe("UNCHECKED");
  });
  it("bounds retries and never retries corruption, missing files or access denial", async () => {
    for (const [status, expectedCalls] of [
      [503, 3],
      [404, 1],
      [403, 1],
    ]) {
      const fetcher = setup(
        vi
          .fn()
          .mockImplementation(
            async () => new Response("unavailable", { status }),
          ),
      );
      const manifest = fixture();
      const report = await scanIntegrity(
        manifest,
        createIntegrityReport(manifest, "hash"),
        { retryDelayMs: 0 },
      );
      expect(fetcher).toHaveBeenCalledTimes(expectedCalls);
      expect(report.entries[0].status).toBe(
        status === 404 ? "MISSING" : "FAILED",
      );
      expect(report.entries[0].attempts).toHaveLength(expectedCalls);
    }
    const fetcher = setup(
      vi
        .fn()
        .mockImplementation(
          async () => new Response(new Uint8Array([3, 2, 1])),
        ),
    );
    const report = await scan();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(report.entries[0].status).toBe("FAILED");
    expect(report.entries[0].attempts?.[0].outcome).toBe("checksum");
    expect(report.entries[0].attempts?.[0].sha256).not.toBe(ref.sha256);
  });
  it("cleans up a timed-out retrieval before retrying with a new controller", async () => {
    let aborted = 0;
    const fetcher = setup(
      vi
        .fn()
        .mockImplementationOnce(
          (_url, options) =>
            new Promise((_resolve, reject) => {
              options.signal.addEventListener(
                "abort",
                () => {
                  aborted++;
                  reject(new Error("deadline"));
                },
                { once: true },
              );
            }),
        )
        .mockImplementation(async () => response()),
    );
    const manifest = fixture();
    const report = await scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      { timeoutMs: 5, retryDelayMs: 0 },
    );
    expect(aborted).toBe(1);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher.mock.calls[0][1].signal).not.toBe(
      fetcher.mock.calls[1][1].signal,
    );
    expect(
      report.entries[0].attempts?.map((attempt) => attempt.outcome),
    ).toEqual(["timeout", "verified"]);
    expect(report.entries[0].status).toBe("VERIFIED");
  });
  it("does not retry after cancellation during backoff", async () => {
    const fetcher = setup(vi.fn().mockRejectedValue(new Error("offline")));
    const manifest = fixture(),
      controller = new AbortController();
    const report = await scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      {
        signal: controller.signal,
        onProgress: (value) => {
          if (value.entries[0].attempts?.length) controller.abort();
        },
      },
    );
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(report.entries[0].status).toBe("UNCHECKED");
    expect(report.finished_at).toBeUndefined();
  });
  it("retries a rejected response body after HTTP 200, without treating corrupt complete bodies as transport errors", async () => {
    const broken = new Response(bytes);
    vi.spyOn(broken, "arrayBuffer").mockRejectedValue(
      new TypeError("controlled body reset"),
    );
    const fetcher = setup(
      vi
        .fn()
        .mockResolvedValueOnce(broken)
        .mockImplementation(async () => response()),
    );
    const manifest = fixture();
    const report = await scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      { retryDelayMs: 0 },
    );
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(
      report.entries[0].attempts?.map((attempt) => attempt.outcome),
    ).toEqual(["transport", "verified"]);
    expect(report.entries[0].status).toBe("VERIFIED");
    expect(report.entries[0].attempts?.[1].sha256).toBe(ref.sha256);
  });
  it("ends the retrieval deadline before CPU hashing without skipping SHA-256", async () => {
    const fetcher = setup(),
      original = webcrypto.subtle.digest.bind(webcrypto.subtle);
    vi.spyOn(webcrypto.subtle, "digest").mockImplementation(
      async (algorithm, data) => {
        await new Promise((resolve) => setTimeout(resolve, 25));
        return original(algorithm, data);
      },
    );
    const manifest = fixture();
    const report = await scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      { timeoutMs: 10 },
    );
    expect(report.entries[0].status).toBe("VERIFIED");
    expect(report.entries[0].attempts?.[0].sha256).toBe(ref.sha256);
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it("computes real SHA-256 and leaves sources unrequested and unchecked", async () => {
    const fetcher = setup();
    const digest = vi.spyOn(webcrypto.subtle, "digest");
    const report = await scan();
    expect(digest).toHaveBeenCalledWith("SHA-256", expect.any(ArrayBuffer));
    expect(integrityCounts(report.entries)).toEqual({
      VERIFIED: 1,
      FAILED: 0,
      MISSING: 0,
      UNCHECKED: 1,
    });
    expect(report.entries[0].checked_at).toBeTruthy();
    expect(report.entries[1].checked_at).toBeUndefined();
    expect(report.finished_at).toBeTruthy();
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[0][0]).not.toContain("private");
    expect(fetcher.mock.calls[0][1]).toMatchObject({ cache: "no-store" });
  });
  it.each([new Uint8Array([1, 2, 4]), new Uint8Array([1])])(
    "rejects altered or truncated bytes",
    async (mutation) => {
      setup(vi.fn().mockResolvedValue(new Response(mutation)));
      const report = await scan();
      expect(report.entries[0].status).toBe("FAILED");
      expect(report.entries[0].reason).toContain("checksum");
      expect(integrityCounts(report.entries).VERIFIED).toBe(0);
    },
  );
  it.each([404, 410, 403, 500])(
    "classifies HTTP %s honestly",
    async (status) => {
      setup(vi.fn().mockResolvedValue(new Response("unavailable", { status })));
      const report = await scan();
      expect(report.entries[0].status).toBe(
        status === 404 || status === 410 ? "MISSING" : "FAILED",
      );
      expect(report.entries[0].reason).toContain(String(status));
    },
  );
  it("records network failures without treating cached bytes as a fresh success", async () => {
    const fetcher = setup();
    const manifest = fixture({ "cached-control.bin": ref });
    await verifiedAsset("cached-control.bin", manifest);
    await verifiedAsset("cached-control.bin", manifest);
    expect(fetcher).toHaveBeenCalledTimes(1);
    fetcher.mockRejectedValue(new Error("offline control"));
    const report = await scan(manifest);
    expect(report.entries[0].status).toBe("FAILED");
    expect(report.entries[0].reason).toContain("offline control");
    expect(fetcher).toHaveBeenCalledTimes(4); // One replay fetch, then three bounded transport attempts.
  });
  it("freshly rechecks recovered bytes and never inherits a forged source status", async () => {
    const fetcher = setup(
      vi
        .fn()
        .mockResolvedValueOnce(new Response("bad"))
        .mockImplementation(async () => response()),
    );
    const manifest = fixture();
    const first = await scan(manifest);
    expect(first.entries[0].status).toBe("FAILED");
    first.entries[1].status = "VERIFIED";
    const next = await scanIntegrity(manifest, first);
    expect(next.entries.map((entry) => entry.status)).toEqual([
      "VERIFIED",
      "UNCHECKED",
    ]);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it.each([
    "../secret",
    "C:/secret",
    "//server/file",
    "dir/../secret",
    "dir/%2e%2e/secret",
    "a?query",
    "a\\secret",
  ])("rejects unsafe path %s before retrieval", async (path) => {
    const fetcher = setup();
    const report = await scan(fixture({ [path]: ref }));
    expect(report.entries[0].status).toBe("FAILED");
    expect(fetcher).not.toHaveBeenCalled();
  });
  it("keeps at most two assets in flight and publishes incremental progress", async () => {
    let active = 0,
      maximum = 0;
    setup(
      vi.fn().mockImplementation(async () => {
        active++;
        maximum = Math.max(active, maximum);
        await new Promise((resolve) => setTimeout(resolve, 5));
        active--;
        return response();
      }),
    );
    const manifest = fixture(
      Object.fromEntries(
        Array.from({ length: 7 }, (_, i) => [`${i}.bin`, ref]),
      ),
    );
    const progress = vi.fn();
    const report = await scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      { onProgress: progress },
    );
    expect(maximum).toBe(2);
    expect(progress.mock.calls.length).toBeGreaterThanOrEqual(7);
    expect(integrityCounts(report.entries).VERIFIED).toBe(7);
  });
  it("keeps canceled requests unchecked and reports timeouts as failed", async () => {
    setup(
      vi.fn().mockImplementation(
        (_url, options) =>
          new Promise((_resolve, reject) => {
            options.signal.addEventListener(
              "abort",
              () => reject(new Error("aborted")),
              { once: true },
            );
          }),
      ),
    );
    const manifest = fixture();
    const controller = new AbortController();
    const pending = scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      { signal: controller.signal },
    );
    controller.abort();
    const canceled = await pending;
    expect(canceled.finished_at).toBeUndefined();
    expect(canceled.entries[0].status).toBe("UNCHECKED");
    const timeout = await scanIntegrity(
      manifest,
      createIntegrityReport(manifest, "hash"),
      { timeoutMs: 5 },
    );
    expect(timeout.entries[0].status).toBe("FAILED");
    expect(timeout.entries[0].reason).toContain("timed out");
  });
  it("loads the manifest independently and hashes its actual retrieved bytes", async () => {
    const payload = JSON.stringify(fixture());
    setup(vi.fn().mockResolvedValue(new Response(payload)));
    const document = await loadManifestDocument({ fresh: true });
    expect(document.manifest).toEqual(fixture());
    expect(document.sha256).toBe(
      createHash("sha256").update(payload).digest("hex"),
    );
  });
  it.each([
    "{",
    JSON.stringify({ schema: "wrong" }),
    JSON.stringify({ ...fixture(), files: { bad: { ...ref, bytes: -1 } } }),
  ])("rejects unusable manifests", async (payload) => {
    setup(vi.fn().mockResolvedValue(new Response(payload)));
    await expect(loadManifestDocument()).rejects.toThrow();
  });
  it("does not reuse a cached success when the expected byte count changes", async () => {
    setup();
    const manifest = fixture({ "size-cache.bin": ref });
    await verifiedAsset("size-cache.bin", manifest);
    const next = {
      ...manifest,
      files: { "size-cache.bin": { ...ref, bytes: 4 } },
    };
    await expect(verifiedAsset("size-cache.bin", next)).rejects.toBeInstanceOf(
      AssetVerificationError,
    );
  });
  it("verifies all 41 genuine portable assets using the browser hash infrastructure", async () => {
    const manifest = JSON.parse(
      readFileSync(resolve("public/data/manifest.json"), "utf8"),
    ) as Manifest;
    const fetcher = setup(
      vi.fn().mockImplementation(async (url: string) => {
        const name = url.slice(url.indexOf("data/") + 5);
        return new Response(
          new Uint8Array(readFileSync(resolve("public/data", name))),
        );
      }),
    );
    const report = await scan(manifest);
    expect(integrityCounts(report.entries)).toEqual({
      VERIFIED: 41,
      FAILED: 0,
      MISSING: 0,
      UNCHECKED: 47,
    });
    expect(fetcher).toHaveBeenCalledTimes(41);
  });
});
