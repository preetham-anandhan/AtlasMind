import React from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CHART_PALETTE } from "../constants/domains.js";

const TOOLTIP_STYLE = {
  backgroundColor: "#FFFFFF",
  border: "1.5px solid #64748B",
  borderRadius: "12px",
  boxShadow: "0 8px 20px rgba(15, 23, 42, 0.08)",
  fontSize: "12px",
  color: "#0F172A",
};

function truncateLabel(val, maxLen = 16) {
  const s = String(val ?? "");
  return s.length > maxLen ? `${s.slice(0, maxLen - 1)}…` : s;
}

export default function ChartCard({ config, data, height = 290, className = "" }) {
  const chartData = Array.isArray(data) ? data : config?.data || [];
  const type = config?.type || "bar";

  return (
    <div
      className={`bg-white border-[1.5px] border-[#64748B] rounded-2xl p-5 shadow-xs flex flex-col ${className}`}
    >
      <div className="mb-4">
        <h3 className="font-display text-sm font-bold text-slate-900">{config?.title}</h3>
        {config?.subtitle && (
          <p className="text-xs text-slate-600 mt-0.5">{config.subtitle}</p>
        )}
      </div>

      {chartData.length === 0 ? (
        <div
          className="flex-1 flex items-center justify-center text-xs text-slate-500 border-[1.5px] border-dashed border-[#64748B] rounded-xl"
          style={{ minHeight: height }}
        >
          No data points available for this selection.
        </div>
      ) : (
        <div className="w-full" style={{ height }}>
          <ResponsiveContainer width="100%" height="100%">
            {type === "horizontal_bar" ? (
              <BarChart
                data={chartData}
                layout="vertical"
                margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#CBD5E1" horizontal={false} />
                <XAxis
                  type="number"
                  tick={{ fill: "#334155", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <YAxis
                  type="category"
                  dataKey={config.xKey || "name"}
                  width={120}
                  tickFormatter={(v) => truncateLabel(v, 16)}
                  tick={{ fill: "#0F172A", fontSize: 11 }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                {(config.series || []).map((s, idx) => (
                  <Bar
                    key={s.key}
                    dataKey={s.key}
                    name={s.label}
                    fill={s.color || CHART_PALETTE[idx % CHART_PALETTE.length]}
                    radius={[0, 6, 6, 0]}
                    barSize={18}
                  />
                ))}
              </BarChart>
            ) : type === "stacked_bar" || type === "bar" ? (
              <BarChart
                data={chartData}
                margin={{ top: 8, right: 14, left: 0, bottom: 10 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#CBD5E1" vertical={false} />
                <XAxis
                  dataKey={config.xKey || "name"}
                  tickFormatter={(v) => truncateLabel(v, 14)}
                  tick={{ fill: "#334155", fontSize: 11 }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: "#334155", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "6px" }} />
                {(config.series || []).map((s, idx) => (
                  <Bar
                    key={s.key}
                    dataKey={s.key}
                    name={s.label}
                    stackId={type === "stacked_bar" ? "stack" : undefined}
                    fill={s.color || CHART_PALETTE[idx % CHART_PALETTE.length]}
                    radius={type === "stacked_bar" ? [0, 0, 0, 0] : [6, 6, 0, 0]}
                    maxBarSize={42}
                  />
                ))}
              </BarChart>
            ) : type === "donut" ? (
              <PieChart>
                <Pie
                  data={chartData}
                  dataKey={config.valueKey || "value"}
                  nameKey={config.nameKey || "name"}
                  cx="50%"
                  cy="46%"
                  innerRadius={56}
                  outerRadius={86}
                  paddingAngle={3}
                  stroke="#FFFFFF"
                  strokeWidth={2}
                >
                  {chartData.map((entry, idx) => (
                    <Cell
                      key={`cell-${entry.name || idx}`}
                      fill={CHART_PALETTE[idx % CHART_PALETTE.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  formatter={(val, name, props) => {
                    const share = props?.payload?.share;
                    return [
                      share !== undefined ? `${val} (${share}%)` : val,
                      name,
                    ];
                  }}
                />
                <Legend
                  verticalAlign="bottom"
                  height={38}
                  wrapperStyle={{ fontSize: "11px" }}
                />
              </PieChart>
            ) : type === "area" ? (
              <AreaChart data={chartData} margin={{ top: 8, right: 14, left: 0, bottom: 6 }}>
                <defs>
                  <linearGradient id="compassAreaFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#00684A" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#00ED64" stopOpacity={0.04} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#CBD5E1" vertical={false} />
                <XAxis
                  dataKey={config.xKey || "name"}
                  tickFormatter={(v) => truncateLabel(v, 12)}
                  tick={{ fill: "#334155", fontSize: 11 }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: "#334155", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                {(config.series || []).map((s) => (
                  <Area
                    key={s.key}
                    type="monotone"
                    dataKey={s.key}
                    name={s.label}
                    stroke={s.color || "#00684A"}
                    strokeWidth={2.5}
                    fillOpacity={1}
                    fill="url(#compassAreaFill)"
                  />
                ))}
              </AreaChart>
            ) : type === "composed_pareto" ? (
              <ComposedChart data={chartData} margin={{ top: 8, right: 14, left: 0, bottom: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#CBD5E1" vertical={false} />
                <XAxis
                  dataKey={config.xKey || "name"}
                  tickFormatter={(v) => truncateLabel(v, 11)}
                  tick={{ fill: "#334155", fontSize: 11 }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="left"
                  tick={{ fill: "#334155", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  domain={[0, 100]}
                  unit="%"
                  tick={{ fill: "#D97706", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} />
                <Legend wrapperStyle={{ fontSize: "12px", paddingTop: "6px" }} />
                <Bar
                  yAxisId="left"
                  dataKey={config.barKey || "revenue"}
                  name="Revenue"
                  fill="#00684A"
                  radius={[6, 6, 0, 0]}
                  maxBarSize={36}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey={config.lineKey || "cumulativePct"}
                  name="Cumulative %"
                  stroke="#D97706"
                  strokeWidth={2.5}
                  dot={{ r: 3, fill: "#D97706" }}
                />
              </ComposedChart>
            ) : (
              <ScatterChart margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#CBD5E1" />
                <XAxis
                  type="number"
                  dataKey={config.xKey || "x"}
                  name={config.xLabel || "X"}
                  tick={{ fill: "#334155", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <YAxis
                  type="number"
                  dataKey={config.yKey || "y"}
                  name={config.yLabel || "Y"}
                  tick={{ fill: "#334155", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                  axisLine={{ stroke: "#64748B" }}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ strokeDasharray: "3 3" }}
                  contentStyle={TOOLTIP_STYLE}
                  formatter={(value, name) => [value, name]}
                  labelFormatter={(_, payload) => payload?.[0]?.payload?.name || ""}
                />
                <Scatter
                  name={config.title || "Points"}
                  data={chartData}
                  fill="#00684A"
                  fillOpacity={0.82}
                />
              </ScatterChart>
            )}
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
