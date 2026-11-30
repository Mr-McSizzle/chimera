import { useEffect, useRef, useState } from "react";
import { cameraAt, sampleAt, verifiedAsset } from "./data";
import type { ConditionName, Manifest, Recording } from "./data";

export function CameraFrame({
  record,
  time,
  manifest,
}: {
  record: Recording;
  time: number;
  manifest: Manifest;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [image, setImage] = useState<HTMLImageElement | null>(null);
  const [error, setError] = useState("");
  const frame = cameraAt(record, time);
  useEffect(() => {
    let cancelled = false,
      url = "";
    setImage(null);
    setError("");
    if (record.camera)
      verifiedAsset(record.camera.atlas, manifest)
        .then((bytes) => {
          url = URL.createObjectURL(new Blob([bytes], { type: "image/png" }));
          const loaded = new Image();
          loaded.onload = () => {
            if (!cancelled) setImage(loaded);
          };
          loaded.onerror = () => setError("Camera atlas could not be decoded");
          loaded.src = url;
        })
        .catch((reason) => {
          if (!cancelled) setError(String(reason));
        });
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [record, manifest]);
  useEffect(() => {
    const context = canvas.current?.getContext("2d");
    if (context && image && frame && record.camera) {
      const { width, height } = record.camera;
      context.clearRect(0, 0, width, height);
      context.drawImage(
        image,
        frame.x,
        frame.y,
        width,
        height,
        0,
        0,
        width,
        height,
      );
    }
  }, [image, frame, record.camera]);
  if (!record.camera)
    return (
      <div className="empty-state">
        Camera imagery was not recorded for this experiment. The flight trace
        and collision metrics are available.
      </div>
    );
  return (
    <div className="camera-view">
      <div className="camera-raster">
        {frame && image ? (
          <canvas
            ref={canvas}
            width={record.camera.width}
            height={record.camera.height}
            aria-label="Recorded camera frame"
          />
        ) : (
          <div className="empty-state">
            {error ||
              (!frame
                ? "Before the first recorded frame"
                : "Loading verified camera image…")}
          </div>
        )}
        <div className="camera-corner tl" />
        <div className="camera-corner tr" />
        <div className="camera-corner bl" />
        <div className="camera-corner br" />
      </div>
      <div className="camera-readout">
        <span>
          {record.camera.width} × {record.camera.height} RGB
        </span>
        <span data-testid="camera-time">
          {frame ? frame.time_s.toFixed(4) + " s" : "No sample"}
        </span>
      </div>
      <small>
        Actual renderer pixels · tiles sampled at {record.camera.display_hz} Hz
      </small>
    </div>
  );
}
function activityColor(value: number, range: number): string {
  const fraction = Math.min(1, Math.abs(value) / (range || 1));
  const target = value >= 0 ? [93, 224, 199] : [147, 143, 220];
  return (
    "rgb(" +
    target
      .map((part, index) =>
        Math.round(
          [21, 37, 48][index] + (part - [21, 37, 48][index]) * fraction,
        ),
      )
      .join(",") +
    ")"
  );
}
function Field({
  values,
  coordinates,
  identifiers,
  range,
  label,
}: {
  values: Float32Array;
  coordinates: number[][];
  identifiers: number[];
  range: number;
  label: string;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [hover, setHover] = useState<string | null>(null);
  const positions = coordinates.map(([u, v]) => [
    1.5 * v,
    -Math.sqrt(3) * (u + v / 2),
  ]);
  const extent = Math.max(...positions.flat().map(Math.abs));
  const pixels = positions.map(([x, y]) => [
    150 + (x / extent) * 129,
    150 - (y / extent) * 129,
  ]);
  useEffect(() => {
    const context = canvas.current?.getContext("2d");
    if (!context) return;
    context.clearRect(0, 0, 300, 300);
    for (let index = 0; index < values.length; index++) {
      context.beginPath();
      context.arc(pixels[index][0], pixels[index][1], 3.2, 0, Math.PI * 2);
      context.fillStyle = activityColor(values[index], range);
      context.fill();
    }
  }, [values, coordinates, range]);
  return (
    <div className="neural-field">
      <strong>{label}</strong>
      <canvas
        ref={canvas}
        width={300}
        height={300}
        aria-label={label + " retinotopic activity"}
        onMouseLeave={() => setHover(null)}
        onMouseMove={(event) => {
          const bounds = event.currentTarget.getBoundingClientRect();
          const x = ((event.clientX - bounds.left) / bounds.width) * 300,
            y = ((event.clientY - bounds.top) / bounds.height) * 300;
          let nearest = 0,
            distance = Infinity;
          pixels.forEach(([px, py], index) => {
            const d = (px - x) ** 2 + (py - y) ** 2;
            if (d < distance) {
              nearest = index;
              distance = d;
            }
          });
          setHover(
            "Node " +
              identifiers[nearest] +
              " · " +
              values[nearest].toPrecision(4) +
              " activity",
          );
        }}
      />
      <span className="node-tooltip">
        {hover || "721 model nodes · hover to inspect"}
      </span>
    </div>
  );
}
export function SpatialFields({
  record,
  population,
  condition,
  time,
  manifest,
}: {
  record: Recording;
  population: string;
  condition: ConditionName;
  time: number;
  manifest: Manifest;
}) {
  const [buffers, setBuffers] = useState<[Float32Array, Float32Array] | null>(
    null,
  );
  const [error, setError] = useState("");
  const baseline = record.conditions.intact,
    altered = record.conditions[condition];
  useEffect(() => {
    let cancelled = false;
    setBuffers(null);
    setError("");
    if (baseline && altered)
      Promise.all([
        verifiedAsset(baseline.spatial.path, manifest),
        verifiedAsset(altered.spatial.path, manifest),
      ])
        .then(([first, second]) => {
          if (!cancelled)
            setBuffers([new Float32Array(first), new Float32Array(second)]);
        })
        .catch((reason) => {
          if (!cancelled) setError(String(reason));
        });
    return () => {
      cancelled = true;
    };
  }, [baseline, altered, manifest]);
  if (!record.layout || !baseline || !altered)
    return (
      <div className="empty-state">
        No retinotopic neural observation is linked to this recording.
      </div>
    );
  if (error)
    return (
      <div role="alert" className="empty-state">
        {error}
      </div>
    );
  if (!buffers)
    return <div className="empty-state">Verifying neural state arrays…</div>;
  const snapshot = sampleAt(baseline.spatial.time_s, time);
  if (snapshot < 0)
    return (
      <div className="empty-state">Before the first neural input sample.</div>
    );
  const populationIndex = record.layout.cell_types.indexOf(population);
  const cellCount = baseline.spatial.shape[2],
    offset =
      (snapshot * record.layout.cell_types.length + populationIndex) *
      cellCount;
  const range = Math.max(
    ...[baseline, altered].flatMap((value) => [
      Math.abs(value.spatial.minimum),
      Math.abs(value.spatial.maximum),
    ]),
  );
  return (
    <>
      <div className="fields-grid">
        <Field
          label="Intact reference"
          range={range}
          coordinates={record.layout.uv[populationIndex]}
          identifiers={record.layout.node_ids[populationIndex]}
          values={buffers[0].subarray(offset, offset + cellCount)}
        />
        <Field
          label={
            condition === "intervened"
              ? "Internal clamp"
              : condition.replaceAll("_", " ")
          }
          range={range}
          coordinates={record.layout.uv[populationIndex]}
          identifiers={record.layout.node_ids[populationIndex]}
          values={buffers[1].subarray(offset, offset + cellCount)}
        />
      </div>
      <div className="spatial-caption">
        <span>
          −{range.toFixed(2)} <i /> +{range.toFixed(2)}
        </span>
        <span data-testid="spatial-time">
          {baseline.spatial.time_s[snapshot].toFixed(4)} s · 4 Hz spatial sample
        </span>
      </div>
      <p className="fine-print">
        Computational retinotopy · shared activity scale · positions from the
        Flyvis node table.
      </p>
    </>
  );
}

type Probe = {
  schema: string;
  role: string;
  body_source_id: string;
  neural_source_id: string;
  simulation_time_s: number[];
  body_sample_time_s: number[];
  body_sample_age_s: number[];
  signal_names: string[];
  intact_signals: number[][];
  perturbed_signals: number[][];
  body_values: number[][];
};
export function EmbodimentProbe({
  record,
  time,
  manifest,
}: {
  record: Recording;
  time: number;
  manifest: Manifest;
}) {
  const [probe, setProbe] = useState<Probe | null>(null);
  const [error, setError] = useState("");
  const path = record.id + "/body-probe.json";
  useEffect(() => {
    let cancelled = false;
    setProbe(null);
    setError("");
    if (manifest.files[path])
      verifiedAsset(path, manifest)
        .then((bytes) => {
          const value = JSON.parse(new TextDecoder().decode(bytes)) as Probe;
          if (
            value.schema !== "chimera.embodiment-probe/1.0" ||
            value.simulation_time_s.length !== value.body_sample_age_s.length
          )
            throw new Error("Invalid embodiment probe");
          if (!cancelled) setProbe(value);
        })
        .catch((reason) => {
          if (!cancelled) setError(String(reason));
        });
    return () => {
      cancelled = true;
    };
  }, [path, manifest]);
  if (!manifest.files[path]) return null;
  const frame = probe ? sampleAt(probe.simulation_time_s, time) : -1;
  return (
    <details className="provenance probe-inspector">
      <summary>
        Recorded embodiment interface{" "}
        <span className="mono">v1.0 / non-actuating</span>
      </summary>
      {error ? (
        <p role="alert">{error}</p>
      ) : probe && frame >= 0 ? (
        <>
          <p>
            Latest past body sample at{" "}
            {probe.body_sample_time_s[frame].toFixed(4)} s. Sample age{" "}
            <span data-testid="probe-age">
              {(probe.body_sample_age_s[frame] * 1000).toFixed(3)} ms
            </span>
            . The same recorded body state is paired with both neural
            conditions.
          </p>
          <table>
            <thead>
              <tr>
                <th>Measured signal group</th>
                <th>Intact mean</th>
                <th>Intervened mean</th>
              </tr>
            </thead>
            <tbody>
              {probe.signal_names.map((name, index) => (
                <tr key={name}>
                  <th>{name.replaceAll("_", " ")}</th>
                  <td>{probe.intact_signals[frame][index].toFixed(6)}</td>
                  <td>{probe.perturbed_signals[frame][index].toFixed(6)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="hash">
            Body source {probe.body_source_id} · Sensory source{" "}
            {probe.neural_source_id}
          </p>
        </>
      ) : (
        <p>
          {probe
            ? "Before the first sensory frame."
            : "Verifying recorded embodiment probe…"}
        </p>
      )}
    </details>
  );
}
