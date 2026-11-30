import { useCallback, useEffect, useRef, useState } from "react";
import { Pause, Play, RotateCcw, SkipForward } from "lucide-react";
import { clampTime } from "./data";
import type { Recording } from "./data";

export function useReplayClock(record: Recording | null) {
  const [time, setTimeState] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const current = useRef(0);
  const duration = record?.duration_s ?? 0;
  const setTime = useCallback(
    (next: number) => {
      current.current = clampTime(next, duration);
      setTimeState(current.current);
    },
    [duration],
  );
  useEffect(() => {
    const start = record?.intervention;
    current.current = start ? (start.start_s + start.end_s) / 2 : 0;
    setTimeState(current.current);
    setPlaying(false);
  }, [record]);
  useEffect(() => {
    if (!playing) return;
    let request = 0,
      last = performance.now();
    const loop = (now: number) => {
      if (now - last >= 33) {
        current.current = clampTime(
          current.current + ((now - last) / 1000) * speed,
          duration,
        );
        last = now;
        setTimeState(current.current);
        if (current.current >= duration) {
          setPlaying(false);
          return;
        }
      }
      request = requestAnimationFrame(loop);
    };
    request = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(request);
  }, [playing, speed, duration]);
  return { time, setTime, playing, setPlaying, speed, setSpeed, duration };
}
export type Clock = ReturnType<typeof useReplayClock>;
export default function ReplayClock({
  clock,
  record,
}: {
  clock: Clock;
  record: Recording;
}) {
  const { time, duration, playing, setPlaying, setTime, speed, setSpeed } =
    clock;
  return (
    <footer className="transport">
      <button
        className="play-button"
        aria-label={playing ? "Pause replay" : "Play replay"}
        onClick={() => {
          if (time >= duration) setTime(0);
          setPlaying(!playing);
        }}
      >
        {playing ? <Pause size={18} /> : <Play size={18} />}
      </button>
      <button
        className="icon-button"
        aria-label="Restart replay"
        onClick={() => {
          setPlaying(false);
          setTime(0);
        }}
      >
        <RotateCcw size={16} />
      </button>
      <div className="time-readout">
        <strong data-testid="simulation-time">{time.toFixed(3)}</strong>
        <span> / {duration.toFixed(2)} s</span>
        <small>SIMULATION TIME</small>
      </div>
      <div className="timeline">
        {record.intervention && (
          <div
            className="window-mark"
            style={{
              left: (record.intervention.start_s / duration) * 100 + "%",
              width:
                ((record.intervention.end_s - record.intervention.start_s) /
                  duration) *
                  100 +
                "%",
            }}
          />
        )}
        <input
          aria-label="Simulation timeline"
          type="range"
          min="0"
          max={duration}
          step={1 / 240}
          value={time}
          onChange={(event) => setTime(Number(event.target.value))}
        />
        <div className="timeline-labels">
          <span>0 s</span>
          <span>
            {record.intervention
              ? "Amber marks the internal intervention window"
              : "Recorded physics trajectory"}
          </span>
          <span>{duration.toFixed(1)} s</span>
        </div>
      </div>
      {record.intervention && (
        <button
          className="quiet-button jump-button"
          onClick={() => setTime(record.intervention!.start_s)}
        >
          <SkipForward size={14} /> Intervention onset
        </button>
      )}
      <label className="speed-control">
        <span className="sr-only">Playback speed</span>
        <select
          aria-label="Playback speed"
          value={speed}
          onChange={(event) => setSpeed(Number(event.target.value))}
        >
          <option value=".25">0.25×</option>
          <option value=".5">0.5×</option>
          <option value="1">1×</option>
          <option value="2">2×</option>
        </select>
      </label>
    </footer>
  );
}
