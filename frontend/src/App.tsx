import { lazy, Suspense, useEffect, useState } from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowRight,
  Box,
  Check,
  ChevronRight,
  CircleDot,
  FlaskConical,
  Layers3,
  Microscope,
  Orbit,
  ScanLine,
  ShieldCheck,
  Timer,
  TriangleAlert,
} from "lucide-react";
import {
  cameraAt,
  conditionLabel,
  CONDITIONS,
  loadIndex,
  loadRecording,
  sampleAt,
} from "./data";
import type { ConditionName, LabIndex, Manifest, Recording } from "./data";
import ReplayClock, { useReplayClock } from "./ReplayClock";
import Charts from "./Charts";
import IntegrityView from "./IntegrityView";
import { CameraFrame, EmbodimentProbe, SpatialFields } from "./Observations";
const Scene = lazy(() => import("./Scene"));
const views = [
  "Embodiment",
  "Neural Surgery",
  "Experiments",
  "Research Findings",
  "Experiment Integrity",
] as const;
type View = (typeof views)[number];
const slugs = ["embodiment", "surgery", "experiments", "findings", "integrity"];
function initialView(): View {
  return views[Math.max(0, slugs.indexOf(location.hash.slice(1)))];
}
function format(value: number | null | undefined, digits = 3) {
  return value == null ? "—" : value.toFixed(digits);
}
export function ControlBar({
  index,
  selected,
  onSelect,
  population,
  onPopulation,
  condition,
  onCondition,
  record,
}: {
  index: LabIndex;
  selected: string;
  onSelect: (id: string) => void;
  population: string;
  onPopulation: (value: string) => void;
  condition: ConditionName;
  onCondition: (condition: ConditionName) => void;
  record: Recording | null;
}) {
  return (
    <div className="control-bar">
      <label className="recording-select">
        <span>RECORDING</span>
        <select
          aria-label="Recording"
          value={selected}
          onChange={(event) => onSelect(event.target.value)}
        >
          {index.recordings.map((entry) => (
            <option key={entry.id} value={entry.id}>
              {entry.title}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span>OBSERVED POPULATION</span>
        <select
          aria-label="Neural population"
          value={population}
          disabled={!record?.layout}
          onChange={(event) => onPopulation(event.target.value)}
        >
          {(record?.layout?.cell_types ?? ["T4a"]).map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <label>
        <span>COMPARE WITH INTACT</span>
        <select
          aria-label="Comparison condition"
          value={condition}
          disabled={!record || !Object.keys(record.conditions).length}
          onChange={(event) => onCondition(event.target.value as ConditionName)}
        >
          {CONDITIONS.filter((name) => !record || record.conditions[name]).map(
            (name) => (
              <option key={name} value={name}>
                {conditionLabel[name]}
              </option>
            ),
          )}
        </select>
      </label>
      <div className="replay-label">
        <CircleDot size={13} /> REPLAY <span>Recorded computation</span>
      </div>
    </div>
  );
}
function Inspection({
  record,
  population,
  condition,
  time,
}: {
  record: Recording;
  population: string;
  condition: ConditionName;
  time: number;
}) {
  const intervention = record.intervention;
  const forced = Boolean(intervention?.cell_types.includes(population));
  const active = Boolean(
    intervention && time >= intervention.start_s && time < intervention.end_s,
  );
  const audit = record.audits?.[condition];
  return (
    <section className="panel inspection">
      <div className="panel-heading">
        <span>
          <Microscope size={15} /> Intervention record
        </span>
        <span className="mono">005 / v1.0</span>
      </div>
      {intervention ? (
        <>
          <div className="intervention-title">
            <div className="circuit-icon">
              <Activity size={24} />
            </div>
            <div>
              <h3>Internal activity clamp</h3>
              <p>Flyvis recurrent state hook</p>
            </div>
          </div>
          <dl className="spec-list">
            <div>
              <dt>Selected circuit</dt>
              <dd>{intervention.cell_types.join(" / ")}</dd>
            </div>
            <div>
              <dt>Forced states</dt>
              <dd>
                {record.audits?.intervened.selected_node_count.toLocaleString()}
              </dd>
            </div>
            <div>
              <dt>Clamp value</dt>
              <dd>{intervention.value} activity</dd>
            </div>
            <div>
              <dt>Window</dt>
              <dd>
                {intervention.start_s.toFixed(2)}–
                {intervention.end_s.toFixed(2)} s
              </dd>
            </div>
            <div>
              <dt>{population} at cursor</dt>
              <dd className={active && forced ? "amber" : "teal"}>
                {forced
                  ? active &&
                    ["intervened", "intervened_repeat"].includes(condition)
                    ? "Clamped internal state"
                    : condition === "sham"
                      ? "Sham · unmodified"
                      : "Reference · unmodified"
                  : "Non-forced population"}
              </dd>
            </div>
            <div>
              <dt>Current condition</dt>
              <dd>{conditionLabel[condition]}</dd>
            </div>
          </dl>
          <div className="check-list">
            {[
              ["sham_exactly_matches_intact", "Sham equals intact"],
              ["restored_intact_exact", "Restored model verified"],
              ["repeated_intervention_exact", "Repeated intervention verified"],
            ].map(([key, label]) => (
              <span key={key}>
                {record.validation?.checks[key] ? (
                  <Check size={13} />
                ) : (
                  <TriangleAlert size={13} />
                )}{" "}
                {label}
                {!record.validation?.checks[key] ? " · failed" : ""}
              </span>
            ))}
          </div>
          {audit && (
            <div className="audit-footer">
              {audit.hook_calls.toLocaleString()} hook calls ·{" "}
              {audit.inference_wall_s_including_adaptation_and_audit.toFixed(3)}{" "}
              s compute
            </div>
          )}
          <p className="fine-print">
            The hook changes recurrent internal states. Non-forced cells can
            respond on subsequent updates.
          </p>
        </>
      ) : (
        <div className="empty-state">
          This recording provides a physics or intact neural reference. Choose a
          validated surgery recording to compare interventions.
        </div>
      )}
    </section>
  );
}
function BodyMetrics({ record, time }: { record: Recording; time: number }) {
  const flight = record.flight;
  if (!flight)
    return (
      <div className="telemetry-strip">
        <span>Controlled visual input</span>
        <span>
          {Object.values(record.conditions)[0]?.time_s.length ?? 0} source
          frames
        </span>
        <span>60 Hz simulated clock</span>
      </div>
    );
  const frame = Math.max(0, sampleAt(flight.time_s, time));
  return (
    <div className="telemetry-strip">
      <div>
        <span>ALTITUDE</span>
        <strong data-testid="altitude">
          {flight.position[frame][2].toFixed(3)} <small>m</small>
        </strong>
      </div>
      <div>
        <span>SPEED</span>
        <strong>
          {Math.hypot(...flight.velocity[frame]).toFixed(3)} <small>m/s</small>
        </strong>
      </div>
      <div>
        <span>PHASE</span>
        <strong>{flight.phase[frame].replaceAll("_", " ")}</strong>
      </div>
      <div>
        <span>BODY SAMPLE</span>
        <strong data-testid="body-time">
          {flight.time_s[frame].toFixed(4)} <small>s</small>
        </strong>
      </div>
    </div>
  );
}
function Provenance({ record }: { record: Recording }) {
  return (
    <details className="provenance">
      <summary>
        <ShieldCheck size={14} /> Model & recording provenance{" "}
        <ChevronRight size={15} />
      </summary>
      <dl className="spec-list">
        <div>
          <dt>Model</dt>
          <dd>
            {record.model
              ? record.model.model_id +
                " / Flyvis " +
                record.model.flyvis_version
              : "Physics recording"}
          </dd>
        </div>
        <div>
          <dt>Model nodes</dt>
          <dd>{record.model?.node_count.toLocaleString() ?? "—"}</dd>
        </div>
        <div>
          <dt>Source experiment</dt>
          <dd className="break">
            {record.baseline_experiment_id ??
              record.flight?.experiment_id ??
              record.id}
          </dd>
        </div>
        <div>
          <dt>Checkpoint SHA-256</dt>
          <dd className="hash">
            {record.model?.checkpoint_sha256 ?? "Not applicable"}
          </dd>
        </div>
        <div>
          <dt>Source SHA-256</dt>
          <dd className="hash">
            {record.source_manifest_sha256 ?? record.source_report_sha256}
          </dd>
        </div>
      </dl>
      <a href={import.meta.env.BASE_URL + "data/manifest.json"} download>
        <ArrowDownToLine size={13} /> Download complete export manifest
      </a>
    </details>
  );
}
function Findings({ index }: { index: LabIndex }) {
  function rate(metrics: unknown, positive: boolean) {
    if (typeof metrics !== "object" || !metrics || Array.isArray(metrics))
      return null;
    const data = metrics as Record<string, unknown>;
    const numerator = positive
      ? data.true_positives
      : (data.false_positives ?? data.false_alarms);
    const denominator = positive
      ? (data.positive_trials ?? data.positives)
      : (data.negative_trials ?? data.negatives);
    return typeof numerator === "number" && typeof denominator === "number"
      ? numerator + " / " + denominator
      : null;
  }
  return (
    <>
      <div className="section-intro">
        <span className="eyebrow">THE EXPERIMENTAL RECORD</span>
        <h1>Evidence includes the failures.</h1>
        <p>Original held-out results, recorded without threshold retuning.</p>
      </div>
      <div className="findings-grid">
        {index.findings.map((finding) => (
          <article className="panel finding" key={finding.id}>
            <div className="finding-top">
              <span className="mono">{finding.id.toUpperCase()}</span>
              <span
                className={
                  finding.status === "PASSED"
                    ? "status success"
                    : "status warning"
                }
              >
                {finding.status === "PASSED" ? (
                  <Check size={13} />
                ) : (
                  <TriangleAlert size={13} />
                )}{" "}
                {finding.status}
              </span>
            </div>
            <h2>{finding.title}</h2>
            <p>{finding.description}</p>
            {rate(finding.metrics, true) && (
              <div className="finding-rates">
                <div>
                  <strong>{rate(finding.metrics, true)}</strong>
                  <span>detections</span>
                </div>
                <div>
                  <strong>{rate(finding.metrics, false)}</strong>
                  <span>false positives</span>
                </div>
              </div>
            )}
            {Boolean(finding.baseline) && (
              <p className="baseline-result">
                Classical expansion · {rate(finding.baseline, true)} detections
                · {rate(finding.baseline, false)} false positives
              </p>
            )}
            {finding.protocol_discrepancy && (
              <p className="protocol-note">{finding.protocol_discrepancy}</p>
            )}
            <details>
              <summary>Source & registered results</summary>
              <code className="hash">{finding.sha256}</code>
              <pre>
                {JSON.stringify(
                  { gate: finding.gate, metrics: finding.metrics },
                  null,
                  2,
                )}
              </pre>
            </details>
          </article>
        ))}
      </div>
      <section className="panel interpretation">
        <h2>What the intervention establishes</h2>
        <p>
          Changing an internal modeled state changes subsequent activity in
          non-forced model cells. Biological responses, reliable obstacle
          detection, and neural flight-control consequences remain unvalidated.
        </p>
        <p>
          All flight stabilization in these recordings uses the existing PID
          controller. The obstacle experiment uses a privileged geometry oracle.
        </p>
      </section>
    </>
  );
}
function FlightComparison({
  index,
  manifest,
}: {
  index: LabIndex;
  manifest: Manifest;
}) {
  const flights = index.recordings.filter((entry) =>
    ["surgery-drone_camera", "collision", "decoy", "hover"].includes(entry.id),
  );
  const [first, setFirst] = useState("surgery-drone_camera"),
    [second, setSecond] = useState("collision");
  const [pair, setPair] = useState<Recording[] | null>(null),
    [error, setError] = useState("");
  useEffect(() => {
    let cancelled = false;
    setPair(null);
    setError("");
    Promise.all(
      [first, second].map((id) =>
        loadRecording(flights.find((entry) => entry.id === id)!.path, manifest),
      ),
    )
      .then((value) => {
        if (!cancelled) setPair(value);
      })
      .catch((reason) => {
        if (!cancelled) setError(String(reason));
      });
    return () => {
      cancelled = true;
    };
  }, [first, second, manifest]);
  const rows: [string, (record: Recording) => string][] = [
    ["Recorded result", (record) => (record.flight?.success ? "PASS" : "FAIL")],
    ["Reset seed", (record) => String(record.flight?.config.random_seed)],
    ["Duration", (record) => record.duration_s.toFixed(2) + " s"],
    [
      "Minimum clearance",
      (record) =>
        record.flight?.safety.minimum_clearance_m == null
          ? "Not measured"
          : format(record.flight.safety.minimum_clearance_m) + " m",
    ],
    [
      "Obstacle contact ticks",
      (record) =>
        String(
          record.flight?.safety.obstacle_contact_physics_ticks ??
            "Not measured",
        ),
    ],
    [
      "First contact",
      (record) =>
        record.flight?.safety.first_contact_simulation_s == null
          ? "None recorded"
          : format(record.flight.safety.first_contact_simulation_s) + " s",
    ],
  ];
  return (
    <section className="panel flight-comparison">
      <div className="panel-heading">
        <span>
          <Layers3 size={15} /> Compare recorded outcomes
        </span>
      </div>
      <div className="comparison-selects">
        {[first, second].map((id, slot) => (
          <select
            key={slot}
            aria-label={
              slot === 0
                ? "First experiment comparison"
                : "Second experiment comparison"
            }
            value={id}
            onChange={(event) =>
              (slot === 0 ? setFirst : setSecond)(event.target.value)
            }
          >
            {flights.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.title}
              </option>
            ))}
          </select>
        ))}
      </div>
      {pair ? (
        <table>
          <tbody>
            {rows.map(([label, get]) => (
              <tr key={label}>
                <th>{label}</th>
                <td>{get(pair[0])}</td>
                <td>{get(pair[1])}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p>{error || "Loading verified results…"}</p>
      )}
      <p className="fine-print">
        Seeds and geometry differ between these recordings. This comparison
        describes saved outcomes.
      </p>
    </section>
  );
}
function Library({
  index,
  manifest,
  onOpen,
}: {
  index: LabIndex;
  manifest: Manifest;
  onOpen: (id: string) => void;
}) {
  return (
    <>
      <div className="section-intro">
        <span className="eyebrow">REPRODUCIBLE RESEARCH</span>
        <h1>The experiment library.</h1>
        <p>
          Seven authentic recordings. Successful controls and failed gates share
          the same record.
        </p>
      </div>
      <div className="library-grid">
        {index.recordings.map((entry) => (
          <button
            className="panel library-card"
            key={entry.id}
            onClick={() => onOpen(entry.id)}
          >
            <div className="library-glyph">
              {entry.kind === "surgery" ? (
                <Activity size={25} />
              ) : (
                <Box size={25} />
              )}
              <span className="mono">
                REPLAY /{" "}
                {entry.kind === "surgery"
                  ? "005"
                  : entry.id === "hover"
                    ? "003C"
                    : "004B"}
              </span>
            </div>
            <h2>{entry.title}</h2>
            <p>{entry.status}</p>
            <div className="library-bottom">
              <span>{entry.duration_s.toFixed(2)} simulated s</span>
              <span>
                Open recording <ArrowRight size={14} />
              </span>
            </div>
          </button>
        ))}
      </div>
      <FlightComparison index={index} manifest={manifest} />
    </>
  );
}
export default function App() {
  const [data, setData] = useState<{
    index: LabIndex;
    manifest: Manifest;
  } | null>(null);
  const [selected, setSelected] = useState(""),
    [record, setRecord] = useState<Recording | null>(null);
  const [error, setError] = useState(""),
    [attempt, setAttempt] = useState(0);
  const [view, setView] = useState<View>(initialView),
    [population, setPopulation] = useState("T4a");
  const [condition, setCondition] = useState<ConditionName>("intervened"),
    [cameraMode, setCameraMode] = useState("follow");
  const clock = useReplayClock(record);
  useEffect(() => {
    let cancelled = false;
    setError("");
    loadIndex()
      .then((value) => {
        if (!cancelled) {
          setData(value);
          setSelected(value.index.default_recording);
        }
      })
      .catch((reason) => {
        if (!cancelled) setError(String(reason));
      });
    return () => {
      cancelled = true;
    };
  }, [attempt]);
  useEffect(() => {
    if (!data || !selected) return;
    let cancelled = false;
    setRecord(null);
    setError("");
    const entry = data.index.recordings.find((value) => value.id === selected);
    if (!entry) {
      setError("Recording is absent from the export index");
      return;
    }
    loadRecording(entry.path, data.manifest)
      .then((value) => {
        if (!cancelled) {
          setRecord(value);
          setCondition(value.kind === "surgery" ? "intervened" : "intact");
          setPopulation("T4a");
        }
      })
      .catch((reason) => {
        if (!cancelled) setError(String(reason));
      });
    return () => {
      cancelled = true;
    };
  }, [data, selected, attempt]);
  useEffect(() => {
    const sync = () => setView(initialView());
    window.addEventListener("hashchange", sync);
    window.addEventListener("popstate", sync);
    return () => {
      window.removeEventListener("hashchange", sync);
      window.removeEventListener("popstate", sync);
    };
  }, []);
  const navigate = (next: View) => {
    setView(next);
    history.pushState(null, "", "#" + slugs[views.indexOf(next)]);
  };
  const choose = (id: string) => {
    clock.setPlaying(false);
    setSelected(id);
  };
  const neural = record?.conditions.intact;
  const currentIndex = neural ? sampleAt(neural.time_s, clock.time) : -1;
  const active = Boolean(
    record?.intervention &&
    clock.time >= record.intervention.start_s &&
    clock.time < record.intervention.end_s,
  );
  const frame = record ? cameraAt(record, clock.time) : null;
  return (
    <div className="app-shell">
      <header className="app-header">
        <a
          className="brand"
          href="#embodiment"
          onClick={(event) => {
            event.preventDefault();
            navigate("Embodiment");
          }}
        >
          <div className="brand-mark">
            <FlaskConical size={23} />
          </div>
          <strong>CHIMERA</strong>
          <span>EMBODIMENT LABORATORY</span>
        </a>
        <div className="header-status">
          <span className="status-dot" />{" "}
          {view === "Experiment Integrity"
            ? "PORTABLE DATA INTEGRITY"
            : record
              ? "VERIFIED REPLAY DATA"
              : "LOADING RESEARCH DATA"}{" "}
          <span className="divider" />
          <span className="mono">v0.6</span>
        </div>
      </header>
      <nav className="main-nav" aria-label="Laboratory views">
        {views.map((name, index) => (
          <button
            key={name}
            aria-current={view === name ? "page" : undefined}
            className={view === name ? "selected" : ""}
            onClick={() => navigate(name)}
          >
            {
              [
                <Orbit size={15} />,
                <Activity size={15} />,
                <Layers3 size={15} />,
                <Microscope size={15} />,
                <ShieldCheck size={15} />,
              ][index]
            }
            {name}
          </button>
        ))}
        <a
          href="https://github.com/TuragaLab/flyvis/tree/v1.2.0"
          target="_blank"
          rel="noreferrer"
        >
          Model reference ↗
        </a>
      </nav>
      <main>
        {data && view !== "Experiment Integrity" && (
          <ControlBar
            index={data.index}
            selected={selected}
            onSelect={choose}
            population={population}
            onPopulation={setPopulation}
            condition={condition}
            onCondition={setCondition}
            record={record}
          />
        )}
        {view === "Experiment Integrity" ? (
          <IntegrityView
            recordings={data?.index.recordings}
            onOpen={(id) => {
              choose(id);
              navigate(
                id.startsWith("surgery") ? "Neural Surgery" : "Embodiment",
              );
            }}
          />
        ) : error ? (
          <section className="panel error-state" role="alert">
            <TriangleAlert />
            <h1>Recording unavailable</h1>
            <p>{error}</p>
            <button
              className="quiet-button"
              onClick={() => {
                setData(null);
                setAttempt((value) => value + 1);
              }}
            >
              Retry verified data
            </button>
          </section>
        ) : !data || !record ? (
          <div className="loading-state">
            <div className="loading-line" />
            <h2>Opening the laboratory</h2>
            <p>Verifying recorded experiment assets…</p>
          </div>
        ) : view === "Research Findings" ? (
          <Findings index={data.index} />
        ) : view === "Experiments" ? (
          <Library
            index={data.index}
            manifest={data.manifest}
            onOpen={(id) => {
              choose(id);
              navigate(
                id.startsWith("surgery") ? "Neural Surgery" : "Embodiment",
              );
            }}
          />
        ) : (
          <>
            <div className="workspace-title">
              <div>
                <span className="eyebrow">
                  {view === "Neural Surgery"
                    ? "COMPUTATIONAL CAUSAL EXPERIMENT"
                    : "BIOLOGICAL VISION / VIRTUAL BODY"}
                </span>
                <h1>
                  {view === "Neural Surgery"
                    ? "Intervene in the circuit. Inspect the response."
                    : "Neural computation, in an artificial body."}
                </h1>
                <p>
                  {view === "Neural Surgery"
                    ? "Compare a real recurrent-state intervention with its intact and sham controls."
                    : "Explore a recorded PyBullet flight and its pretrained fruit-fly visual responses."}
                </p>
              </div>
              <div className="recording-context">
                <span className={active ? "amber" : "teal"}>
                  <CircleDot size={12} />
                  {active ? "INTERVENTION WINDOW" : "RECORDED OBSERVATION"}
                </span>
                <small>
                  {record.model
                    ? "Flyvis " +
                      record.model.flyvis_version +
                      " · " +
                      record.model.model_id
                    : "Real PyBullet collision control"}
                </small>
              </div>
            </div>
            <div
              className={
                "workspace-grid " +
                (view === "Neural Surgery" ? "surgery-grid" : "")
              }
            >
              <section className="panel body-panel">
                <div className="panel-heading">
                  <span>
                    <Box size={15} />{" "}
                    {record.flight ? "Virtual embodiment" : "Sensory fixture"}
                  </span>
                  <div className="view-switch" aria-label="3D camera view">
                    {["orbit", "follow", "overhead"].map((mode) => (
                      <button
                        key={mode}
                        disabled={!record.flight}
                        className={cameraMode === mode ? "selected" : ""}
                        aria-label={mode + " camera"}
                        onClick={() => setCameraMode(mode)}
                      >
                        {mode}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="scene">
                  <Suspense
                    fallback={
                      <div className="empty-state">
                        Loading recorded body view…
                      </div>
                    }
                  >
                    <Scene
                      record={record}
                      time={clock.time}
                      mode={cameraMode}
                    />
                  </Suspense>
                  {record.flight && (
                    <>
                      <div className="scene-caption">
                        <span className="status-dot" /> Recorded CF2X pose{" "}
                        <small>World XYZ · Z up · meters</small>
                      </div>
                      <div className="scene-legend">
                        <span className="teal-line" /> Recorded trajectory{" "}
                        {record.flight.simulation_info.obstacle_scene?.box && (
                          <>
                            <span className="amber-line" /> Collision geometry
                          </>
                        )}
                      </div>
                    </>
                  )}
                </div>
                <BodyMetrics record={record} time={clock.time} />
              </section>
              <section className="panel sensory-panel">
                <div className="panel-heading">
                  <span>
                    <ScanLine size={15} /> Sensory observation
                  </span>
                  <span className="mono">
                    {frame ? "TICK " + frame.tick : "RGB / SOURCE"}
                  </span>
                </div>
                <CameraFrame
                  record={record}
                  time={clock.time}
                  manifest={data.manifest}
                />
                <div className="sensory-footnote">
                  Camera → luminance sampling → pretrained Flyvis
                </div>
              </section>
              <section className="panel neural-panel">
                <div className="panel-heading">
                  <span>
                    <Activity size={15} /> {population} activity
                  </span>
                  <span className="mono">
                    {currentIndex >= 0
                      ? neural!.time_s[currentIndex].toFixed(4) + " s"
                      : "NO SAMPLE"}
                  </span>
                </div>
                <div className="chart-legend">
                  <span>
                    <i className="teal-line" /> Intact
                  </span>
                  <span>
                    <i className="amber-line" /> {conditionLabel[condition]}
                  </span>
                  <small>Click a trace to inspect time</small>
                </div>
                <Charts
                  record={record}
                  population={population}
                  condition={condition}
                  time={clock.time}
                  onTime={clock.setTime}
                />
                <div className="population-note">
                  {
                    data.index.population_notes[
                      population.startsWith("T4") ? "T4" : "T5"
                    ]
                  }
                </div>
              </section>
              <Inspection
                record={record}
                population={population}
                condition={condition}
                time={clock.time}
              />
              <section className="panel spatial-panel">
                <div className="panel-heading">
                  <span>
                    <CircleDot size={15} /> Measured population field
                  </span>
                  <span className="mono">{population} / MODEL COORDINATES</span>
                </div>
                <SpatialFields
                  record={record}
                  population={population}
                  condition={condition}
                  time={clock.time}
                  manifest={data.manifest}
                />
              </section>
              <section className="panel propagation-panel">
                <div className="panel-heading">
                  <span>
                    <Timer size={15} /> Propagation into non-forced cells
                  </span>
                </div>
                {record.comparisons ? (
                  <>
                    <div className="effect-grid">
                      <div>
                        <span>FORCED RMSE</span>
                        <strong>
                          {format(record.comparisons.direct.all_frames.rmse, 5)}
                        </strong>
                      </div>
                      <div>
                        <span>NON-FORCED ONE-HOP RMSE</span>
                        <strong className="teal">
                          {format(
                            record.comparisons.one_hop.all_frames.rmse,
                            5,
                          )}
                        </strong>
                      </div>
                    </div>
                    <Charts
                      record={record}
                      population={population}
                      condition="intervened"
                      time={clock.time}
                      onTime={clock.setTime}
                      group="one_hop"
                    />
                    <p className="fine-print">
                      Intervention − intact RMSE. First non-forced change at{" "}
                      {record.comparisons.first_nonforced_change_frame === null
                        ? "no observed frame"
                        : neural!.time_s[
                            record.comparisons.first_nonforced_change_frame
                          ].toFixed(4) + " s"}
                      . Group membership follows nonzero modeled outgoing edges.
                    </p>
                  </>
                ) : (
                  <div className="empty-state">
                    Select a Neural Surgery recording for a paired causal
                    comparison.
                  </div>
                )}
              </section>
            </div>
            <section
              className="pipeline-strip"
              aria-label="Non-actuating embodiment contract"
            >
              {data.index.contract.flow.map((name, index) => (
                <span key={name}>
                  {name}
                  {index < data.index.contract.flow.length - 1 && (
                    <ChevronRight size={14} />
                  )}
                </span>
              ))}
              <small>
                Observation & comparison contract · recorded body feedback · PID
                stabilization
              </small>
            </section>
            <EmbodimentProbe
              record={record}
              time={clock.time}
              manifest={data.manifest}
            />
            <Provenance record={record} />
            <p className="scientific-scope">{data.index.scientific_scope}</p>
          </>
        )}
      </main>
      {record && view !== "Experiment Integrity" && (
        <ReplayClock clock={clock} record={record} />
      )}
    </div>
  );
}
