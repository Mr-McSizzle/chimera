import { z } from "zod";

export const CONDITIONS = [
  "intact",
  "sham",
  "intervened",
  "intact_restored",
  "intervened_repeat",
] as const;
export type ConditionName = (typeof CONDITIONS)[number];
export const conditionLabel: Record<ConditionName, string> = {
  intact: "Intact reference",
  sham: "Sham control",
  intervened: "T4 intervention",
  intact_restored: "Restored intact",
  intervened_repeat: "Repeated intervention",
};
const numbers = z.array(z.number().finite());
const vectors = z.array(numbers);
const cameraSchema = z.object({
  atlas: z.string(),
  width: z.number(),
  height: z.number(),
  atlas_width: z.number(),
  atlas_height: z.number(),
  native_hz: z.number(),
  display_hz: z.number(),
  source_sha256: z.string(),
  frames: z.array(
    z.object({
      time_s: z.number(),
      tick: z.number(),
      source_index: z.number(),
      x: z.number(),
      y: z.number(),
    }),
  ),
});
const conditionSchema = z.object({
  time_s: numbers,
  ticks: numbers,
  means: z.record(z.string(), numbers),
  spatial: z.object({
    path: z.string(),
    time_s: numbers,
    source_indices: numbers,
    shape: numbers,
    dtype: z.literal("float32-le"),
    minimum: z.number(),
    maximum: z.number(),
    display_hz: z.number(),
  }),
});
const flightSchema = z.object({
  experiment_id: z.string(),
  config: z.object({
    control_hz: z.number(),
    physics_hz: z.number(),
    random_seed: z.number(),
  }),
  simulation_info: z.object({
    obstacle_scene: z
      .object({
        policy: z.string(),
        box: z
          .object({ center_xyz_m: numbers, half_extent_xyz_m: numbers })
          .nullable(),
      })
      .optional(),
  }),
  success: z.boolean(),
  time_s: numbers,
  position: vectors,
  quaternion: vectors,
  velocity: vectors,
  attitude: vectors,
  phase: z.array(z.string()),
  contact: z.array(z.boolean()),
  safety: z
    .object({
      minimum_clearance_m: z.number().nullable().optional(),
      obstacle_contact_physics_ticks: z.number().optional(),
      first_contact_simulation_s: z.number().nullable().optional(),
    })
    .passthrough(),
  errors: z.array(z.string()),
});
const auditSchema = z
  .object({
    hook_calls: z.number(),
    clamped_frames: z.number(),
    selected_node_count: z.number(),
    maximum_internal_clamp_error: z.number().nullable(),
    weights_before_sha256: z.string(),
    weights_after_sha256: z.string(),
    inference_wall_s_including_adaptation_and_audit: z.number(),
  })
  .passthrough();
const distribution = z
  .object({
    rmse: z.number().nullable(),
    mean_delta: z.number().nullable(),
    mean_abs_delta: z.number().nullable(),
    changed_values: z.number(),
  })
  .passthrough();
const groupSchema = z
  .object({ all_frames: distribution, active_frames: distribution })
  .passthrough();
export const recordingSchema = z.object({
  schema: z.literal("chimera.lab-recording/1.0"),
  id: z.string(),
  title: z.string(),
  kind: z.enum(["surgery", "flight"]),
  role: z.literal("REPLAY"),
  duration_s: z.number().positive(),
  camera: cameraSchema.nullable(),
  flight: flightSchema.nullable(),
  layout: z
    .object({
      cell_types: z.array(z.string()),
      node_ids: vectors,
      uv: z.array(vectors),
      label: z.string(),
    })
    .nullable(),
  conditions: z.record(z.string(), conditionSchema),
  model: z
    .object({
      model_id: z.string(),
      flyvis_version: z.string(),
      node_count: z.number(),
      edge_count: z.number(),
      checkpoint_sha256: z.string(),
      connectome_sha256: z.string(),
    })
    .passthrough()
    .nullable(),
  intervention: z
    .object({
      cell_types: z.array(z.string()),
      start_s: z.number(),
      end_s: z.number(),
      value: z.number(),
      mode: z.string(),
    })
    .nullable(),
  audits: z.record(z.string(), auditSchema).optional(),
  validation: z
    .object({ status: z.string(), checks: z.record(z.string(), z.boolean()) })
    .optional(),
  comparisons: z
    .object({
      direct: groupSchema,
      one_hop: groupSchema,
      other: groupSchema,
      first_nonforced_change_frame: z.number().nullable(),
    })
    .passthrough()
    .optional(),
  group_traces: z
    .record(
      z.string(),
      z.object({
        intact_mean: numbers,
        intervened_mean: numbers,
        delta_rmse: numbers,
      }),
    )
    .optional(),
  source_manifest_sha256: z.string().optional(),
  source_report_sha256: z.string().optional(),
  baseline_experiment_id: z.string().optional(),
  limitations: z.array(z.string()).optional(),
});
export type Recording = z.infer<typeof recordingSchema>;
export const indexSchema = z.object({
  schema: z.literal("chimera.lab-export/1.0"),
  default_recording: z.string(),
  recordings: z.array(
    z.object({
      id: z.string(),
      title: z.string(),
      kind: z.string(),
      path: z.string(),
      duration_s: z.number(),
      status: z.string(),
    }),
  ),
  findings: z.array(
    z.object({
      id: z.string(),
      title: z.string(),
      status: z.enum(["PASSED", "FAILED"]),
      description: z.string(),
      metrics: z.unknown(),
      baseline: z.unknown().optional(),
      gate: z.unknown().optional(),
      protocol_discrepancy: z.string().optional(),
      source: z.string(),
      sha256: z.string(),
    }),
  ),
  contract: z.object({
    schema: z.string(),
    flow: z.array(z.string()),
    body_state_alignment: z.string(),
    role: z.string(),
  }),
  scientific_scope: z.string(),
  population_notes: z.object({
    T4: z.string(),
    T5: z.string(),
    spatial: z.string(),
  }),
});
export type LabIndex = z.infer<typeof indexSchema>;
const manifestSchema = z.object({
  schema: z.literal("chimera.lab-export/1.0"),
  files: z.record(
    z.string(),
    z.object({
      sha256: z.string().regex(/^[a-f0-9]{64}$/),
      bytes: z.number().int().nonnegative(),
    }),
  ),
  sources: z.record(
    z.string(),
    z.object({
      sha256: z.string().regex(/^[a-f0-9]{64}$/),
      bytes: z.number().int().nonnegative(),
    }),
  ),
  exporter_sha256: z.string(),
});
export type Manifest = z.infer<typeof manifestSchema>;
const BASE = import.meta.env.BASE_URL + "data/";
const cache = new Map<string, Promise<ArrayBuffer>>();

export interface AssetOptions {
  fresh?: boolean;
  signal?: AbortSignal;
  onTransfer?: (event: AssetTransferEvent) => void;
}
export interface AssetTransferEvent {
  stage: "headers" | "retrieved" | "hashed" | "verified";
  elapsed_ms: number;
  http_status: number;
  bytes?: number;
  sha256?: string;
}
export class AssetVerificationError extends Error {
  constructor(
    public kind: "missing" | "fetch" | "checksum" | "unregistered",
    message: string,
    public httpStatus?: number,
  ) {
    super(message);
    this.name = "AssetVerificationError";
  }
}
export async function sha256Hex(bytes: ArrayBuffer): Promise<string> {
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(hash), (value) =>
    value.toString(16).padStart(2, "0"),
  ).join("");
}
export async function loadManifestDocument(options: AssetOptions = {}) {
  const response = await fetch(BASE + "manifest.json", {
    cache: options.fresh ? "no-store" : "default",
    signal: options.signal,
  });
  if (!response.ok)
    throw new Error(
      "Dataset manifest unavailable (HTTP " + response.status + ")",
    );
  const bytes = await response.arrayBuffer();
  const manifest = manifestSchema.parse(
    JSON.parse(new TextDecoder().decode(bytes)),
  );
  return { manifest, sha256: await sha256Hex(bytes) };
}

export function sampleAt(times: number[], time: number): number {
  let low = 0,
    high = times.length;
  while (low < high) {
    const middle = (low + high) >>> 1;
    if (times[middle] <= time) low = middle + 1;
    else high = middle;
  }
  return low - 1;
}
export function clampTime(time: number, duration: number): number {
  return Math.max(0, Math.min(duration, Number.isFinite(time) ? time : 0));
}
export function cameraAt(record: Recording, time: number) {
  if (!record.camera) return null;
  const index = sampleAt(
    record.camera.frames.map((frame) => frame.time_s),
    time,
  );
  return index < 0 ? null : record.camera.frames[index];
}
export function validateRecording(value: unknown): Recording {
  const record = recordingSchema.parse(value);
  for (const condition of Object.values(record.conditions)) {
    if (
      condition.time_s.some(
        (time, i) => i > 0 && time <= condition.time_s[i - 1],
      ) ||
      Object.values(condition.means).some(
        (values) => values.length !== condition.time_s.length,
      ) ||
      condition.ticks.length !== condition.time_s.length
    )
      throw new Error("Neural clock and values disagree");
  }
  if (
    record.flight &&
    (record.flight.position.length !== record.flight.time_s.length ||
      record.flight.quaternion.length !== record.flight.time_s.length)
  )
    throw new Error("Flight clock and pose disagree");
  return record;
}
export async function verifiedAsset(
  path: string,
  manifest: Manifest,
  options: AssetOptions = {},
): Promise<ArrayBuffer> {
  if (!manifest.files[path])
    throw new AssetVerificationError(
      "unregistered",
      "Unregistered dataset asset: " + path,
    );
  const cacheKey =
    path + ":" + manifest.files[path].sha256 + ":" + manifest.files[path].bytes;
  const retrieve = async () => {
    const start = performance.now();
    let response: Response;
    try {
      response = await fetch(
        BASE + path,
        options.fresh || options.signal
          ? {
              cache: options.fresh ? "no-store" : "default",
              signal: options.signal,
            }
          : undefined,
      );
    } catch (error) {
      if (options.signal?.aborted) throw error;
      throw new AssetVerificationError(
        "fetch",
        "Could not retrieve " + path + ": " + String(error),
      );
    }
    options.onTransfer?.({
      stage: "headers",
      elapsed_ms: performance.now() - start,
      http_status: response.status,
    });
    if (!response.ok) {
      await response.body?.cancel().catch(() => undefined);
      throw new AssetVerificationError(
        response.status === 404 || response.status === 410
          ? "missing"
          : "fetch",
        "Dataset asset unavailable: " +
          path +
          " (HTTP " +
          response.status +
          ")",
        response.status,
      );
    }
    let bytes: ArrayBuffer;
    try {
      bytes = await response.arrayBuffer();
    } catch (error) {
      if (options.signal?.aborted) throw error;
      throw new AssetVerificationError(
        "fetch",
        "Could not read " + path + ": " + String(error),
        response.status,
      );
    }
    options.onTransfer?.({
      stage: "retrieved",
      elapsed_ms: performance.now() - start,
      http_status: response.status,
      bytes: bytes.byteLength,
    });
    const hex = await sha256Hex(bytes);
    options.onTransfer?.({
      stage: "hashed",
      elapsed_ms: performance.now() - start,
      http_status: response.status,
      bytes: bytes.byteLength,
      sha256: hex,
    });
    if (
      hex !== manifest.files[path].sha256 ||
      bytes.byteLength !== manifest.files[path].bytes
    )
      throw new AssetVerificationError(
        "checksum",
        "Dataset checksum mismatch: " + path,
      );
    options.onTransfer?.({
      stage: "verified",
      elapsed_ms: performance.now() - start,
      http_status: response.status,
      bytes: bytes.byteLength,
      sha256: hex,
    });
    return bytes;
  };
  // Explicit checks never reuse replay's in-memory promises or HTTP cache.
  if (options.fresh || options.signal) return retrieve();
  if (!cache.has(cacheKey)) {
    const promise = retrieve();
    cache.set(cacheKey, promise);
    promise.catch(() => cache.delete(cacheKey));
  }
  return cache.get(cacheKey)!;
}
export async function loadIndex(): Promise<{
  index: LabIndex;
  manifest: Manifest;
}> {
  const { manifest } = await loadManifestDocument();
  const bytes = await verifiedAsset("index.json", manifest);
  const index = indexSchema.parse(JSON.parse(new TextDecoder().decode(bytes)));
  if (!index.recordings.some((record) => record.id === index.default_recording))
    throw new Error("Default recording missing");
  return { index, manifest };
}
export async function loadRecording(path: string, manifest: Manifest) {
  return validateRecording(
    JSON.parse(new TextDecoder().decode(await verifiedAsset(path, manifest))),
  );
}
export const assetURL = (path: string) => BASE + path;
