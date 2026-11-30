import { memo } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { Recording, ConditionName } from "./data";
import { conditionLabel } from "./data";

const StaticPlot = memo(function StaticPlot({
  record,
  population,
  condition,
  onTime,
  group = "population",
}: {
  record: Recording;
  population: string;
  condition: ConditionName;
  onTime: (time: number) => void;
  group?: string;
}) {
  const intact = record.conditions.intact;
  if (!intact)
    return (
      <div className="empty-state">
        This recording has no neural observation archive.
      </div>
    );
  const compared = record.conditions[condition];
  const traces = record.group_traces?.[group];
  const data = intact.time_s.map((time_s, index) => ({
    time_s,
    intact: traces
      ? traces.intact_mean[index]
      : intact.means[population][index],
    compared: traces
      ? traces.intervened_mean[index]
      : compared?.means[population][index],
    difference: traces?.delta_rmse[index],
  }));
  return (
    <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={0}>
      <LineChart
        data={data}
        margin={{ top: 8, right: 10, left: -15, bottom: 0 }}
        onClick={(event) => {
          const value = Number(event.activeLabel);
          if (Number.isFinite(value)) onTime(value);
        }}
      >
        <CartesianGrid
          stroke="#24313a"
          strokeDasharray="2 5"
          vertical={false}
        />
        <XAxis
          dataKey="time_s"
          type="number"
          domain={[0, record.duration_s]}
          tickFormatter={(value) => value.toFixed(1) + "s"}
          tick={{ fill: "#8397a6", fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          minTickGap={40}
        />
        <YAxis
          tick={{ fill: "#8397a6", fontSize: 10 }}
          tickFormatter={(value) => value.toFixed(2)}
          axisLine={false}
          tickLine={false}
          width={58}
        />
        <Tooltip
          contentStyle={{
            background: "#0d171f",
            border: "1px solid #344550",
            borderRadius: 5,
            fontSize: 12,
          }}
          labelFormatter={(value) => Number(value).toFixed(4) + " simulated s"}
          formatter={(value) => Number(value).toPrecision(5)}
        />
        {record.intervention && (
          <ReferenceArea
            x1={record.intervention.start_s}
            x2={record.intervention.end_s}
            fill="#d4a36a"
            fillOpacity={0.09}
          />
        )}
        {traces ? (
          <Line
            dataKey="difference"
            name="Non-forced paired RMSE"
            stroke="#71d5cf"
            strokeWidth={1.8}
            dot={false}
            isAnimationActive={false}
          />
        ) : (
          <>
            <Line
              dataKey="intact"
              name="Intact"
              stroke="#6cd8cc"
              strokeWidth={1.6}
              dot={false}
              isAnimationActive={false}
            />
            <Line
              dataKey="compared"
              name={conditionLabel[condition]}
              stroke="#e8b77b"
              strokeWidth={1.6}
              dot={false}
              isAnimationActive={false}
            />
          </>
        )}
      </LineChart>
    </ResponsiveContainer>
  );
});

export default function Charts({
  time,
  ...props
}: {
  record: Recording;
  population: string;
  condition: ConditionName;
  time: number;
  onTime: (time: number) => void;
  group?: string;
}) {
  return (
    <div
      className="chart"
      data-testid={"chart-" + (props.group ?? "population")}
    >
      <StaticPlot {...props} />
      {props.record.conditions.intact && (
        <div className="chart-cursor-layer" aria-hidden="true">
          <i style={{ left: (time / props.record.duration_s) * 100 + "%" }} />
        </div>
      )}
    </div>
  );
}
