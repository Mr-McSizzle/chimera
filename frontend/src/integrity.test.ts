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
    expect(fetcher).toHaveBeenCalledTimes(2);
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
