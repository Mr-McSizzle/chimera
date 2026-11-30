import { describe, expect, it, vi, afterEach } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { webcrypto } from "node:crypto";
import {
  cameraAt,
  clampTime,
  indexSchema,
  sampleAt,
  validateRecording,
  verifiedAsset,
} from "./data";
const read = (name: string) =>
  JSON.parse(readFileSync(resolve("public/data", name), "utf8"));
const source = read("surgery-drone_camera/recording.json");
const record = validateRecording(source);
afterEach(() => vi.unstubAllGlobals());
describe("authentic replay contracts", () => {
  it("loads the seven recorded experiments and all negative findings", () => {
    const index = indexSchema.parse(read("index.json"));
    expect(index.recordings).toHaveLength(7);
    expect(
      index.findings.filter((row) => row.status === "FAILED"),
    ).toHaveLength(3);
  });
  it("selects the latest past sample and exposes missing initial samples", () => {
    expect(sampleAt([0.01, 0.02, 0.03], 0.025)).toBe(1);
    expect(sampleAt([0.01, 0.02, 0.03], 0.02)).toBe(1);
    expect(sampleAt([0.01, 0.02], 0)).toBe(-1);
  });
  it("clamps playback without inventing time outside the recording", () => {
    expect(clampTime(-1, 16.5)).toBe(0);
    expect(clampTime(20, 16.5)).toBe(16.5);
    expect(clampTime(NaN, 16.5)).toBe(0);
  });
  it("keeps camera, neural and body data at or before the cursor", () => {
    const time = 6.18,
      frame = cameraAt(record, time)!;
    expect(frame.time_s).toBeLessThanOrEqual(time);
    expect(frame.time_s).toBe(6.016666666666667);
    expect(
      record.conditions.intact.time_s[
        sampleAt(record.conditions.intact.time_s, time)
      ],
    ).toBeLessThanOrEqual(time);
    expect(
      record.flight!.time_s[sampleAt(record.flight!.time_s, time)],
    ).toBeLessThanOrEqual(time);
    expect(cameraAt(record, 0)).toBeNull();
  });
  it("compares original sham, restoration and genuine intervention data", () => {
    expect(record.conditions.sham.means.T4a).toEqual(
      record.conditions.intact.means.T4a,
    );
    expect(record.conditions.intact_restored.means.T4a).toEqual(
      record.conditions.intact.means.T4a,
    );
    expect(record.conditions.intervened.means.T4a).not.toEqual(
      record.conditions.intact.means.T4a,
    );
    expect(record.conditions.intervened_repeat.means.T5a).toEqual(
      record.conditions.intervened.means.T5a,
    );
  });
  it("rejects incompatible schema and malformed time series", () => {
    expect(() => validateRecording({ ...source, schema: "unknown" })).toThrow();
    const broken = structuredClone(source);
    broken.conditions.intact.means.T4a.pop();
    expect(() => validateRecording(broken)).toThrow("clock");
  });
  it("rejects missing and corrupted assets instead of generating substitute responses", async () => {
    vi.stubGlobal("crypto", webcrypto);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(new Uint8Array([1, 2, 3]))),
    );
    const manifest = {
      schema: "chimera.lab-export/1.0" as const,
      exporter_sha256: "0".repeat(64),
      sources: {},
      files: { "corrupt-test.bin": { bytes: 3, sha256: "0".repeat(64) } },
    };
    await expect(verifiedAsset("absent.bin", manifest)).rejects.toThrow(
      "Unregistered",
    );
    await expect(verifiedAsset("corrupt-test.bin", manifest)).rejects.toThrow(
      "checksum",
    );
  });
});

it("refreshes cached assets when a new manifest supplies a different hash", async () => {
  vi.stubGlobal("crypto", webcrypto);
  const first = new Uint8Array([1, 2, 3]);
  const second = new Uint8Array([4, 5, 6]);
  const hash = async (bytes: Uint8Array<ArrayBuffer>) =>
    Array.from(
      new Uint8Array(await webcrypto.subtle.digest("SHA-256", bytes)),
      (value) => value.toString(16).padStart(2, "0"),
    ).join("");
  const manifest = {
    schema: "chimera.lab-export/1.0" as const,
    sources: {},
    exporter_sha256: "0".repeat(64),
    files: { "versioned-test.bin": { bytes: 3, sha256: await hash(first) } },
  };
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(new Response(first))
    .mockResolvedValueOnce(new Response(second));
  vi.stubGlobal("fetch", fetcher);
  expect(
    new Uint8Array(await verifiedAsset("versioned-test.bin", manifest)),
  ).toEqual(first);
  const next = {
    ...manifest,
    files: { "versioned-test.bin": { bytes: 3, sha256: await hash(second) } },
  };
  expect(
    new Uint8Array(await verifiedAsset("versioned-test.bin", next)),
  ).toEqual(second);
  expect(fetcher).toHaveBeenCalledTimes(2);
});
