"use client";

import React, { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { PieChart } from "lucide-react";
import { DepthLogCharts, TelemetryCharts } from "@/components/TelemetryCharts";
import { STATE_COLORS } from "@/lib/constants";
import { buildSparkline, formatTemplate } from "@/lib/format";
import type { AnalyzeResponse, TelemetryPoint } from "@/types/drillsense";

interface OverviewViewProps {
  data: AnalyzeResponse;
  points: TelemetryPoint[];
  stateLabels: Record<string, string>;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

export function OverviewView({ data, points, stateLabels, t }: OverviewViewProps) {
  const [chartMode, setChartMode] = useState<"time" | "depth">("time");
  const m = data.metrics;

  const kpis = useMemo(() => {
    const ropSpark = buildSparkline(data.telemetry?.rop_m_h ?? []);
    const scoreSpark = buildSparkline(data.telemetry?.anomaly_score ?? []);
    const mseSpark = buildSparkline(data.telemetry?.mse_mpa ?? []);

    return [
      {
        label: t("kpi_samples"),
        value: Number(m.n_rows ?? 0).toLocaleString(),
        sub: formatTemplate(t("kpi_mode_sub"), { mode: data.model_key.toUpperCase() }),
        spark: ropSpark,
        color: "#0284C7",
      },
      {
        label: t("kpi_alerts"),
        value: Number(m.n_alerts ?? 0).toLocaleString(),
        sub: formatTemplate(t("kpi_rate_sub"), { pct: Number(m.alert_rate_pct ?? 0).toFixed(2) }),
        spark: scoreSpark,
        color: "#DC2626",
      },
      {
        label: t("kpi_drill_alerts"),
        value: Number(m.drilling_alerts ?? 0).toLocaleString(),
        sub: formatTemplate(t("kpi_drill_sub"), { pct: Number(m.drilling_alert_rate_pct ?? 0).toFixed(2) }),
        spark: mseSpark,
        color: "#0F766E",
      },
      {
        label: t("kpi_events"),
        value: Number(m.n_events ?? 0).toLocaleString(),
        sub: formatTemplate(t("kpi_dur_sub"), { dur: Number(m.median_event_dur_sec ?? 0).toFixed(0) }),
        spark: scoreSpark,
        color: "#D97706",
      },
    ];
  }, [data, m, t]);

  const sortedStates = useMemo(() => {
    return [...(data.state_summary ?? [])]
      .sort((a, b) => a.duration_hours - b.duration_hours)
      .map((s) => ({
        ...s,
        label: stateLabels[s.operational_state] ?? s.operational_state,
        color: STATE_COLORS[s.operational_state] ?? "#64748B",
      }));
  }, [data.state_summary, stateLabels]);

  return (
    <div className="space-y-6">
      {/* 4 KPI Cards with Sparklines */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {kpis.map((kpi, idx) => {
          const sparkData = kpi.spark.map((v, i) => ({ i, v }));
          return (
            <div
              key={idx}
              className="ds-theme-transition rounded-2xl border p-4 flex flex-col justify-between"
              style={{
                backgroundColor: "var(--ds-surface)",
                borderColor: "var(--ds-border)",
              }}
            >
              <div>
                <p className="text-xs font-medium" style={{ color: "var(--ds-text-muted)" }}>
                  {kpi.label}
                </p>
                <p className="mt-1 text-2xl font-extrabold tracking-tight" style={{ color: "var(--ds-text)" }}>
                  {kpi.value}
                </p>
                <p className="mt-0.5 text-xs font-medium" style={{ color: "var(--ds-text-subtle)" }}>
                  {kpi.sub}
                </p>
              </div>
              {sparkData.length > 1 && (
                <div className="mt-3 h-12 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={sparkData} margin={{ top: 2, right: 0, left: 0, bottom: 0 }}>
                      <defs>
                        <linearGradient id={`sparkGrad-${idx}`} x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor={kpi.color} stopOpacity={0.38} />
                          <stop offset="95%" stopColor={kpi.color} stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <Area
                        type="monotone"
                        dataKey="v"
                        stroke={kpi.color}
                        strokeWidth={1.75}
                        fill={`url(#sparkGrad-${idx})`}
                        dot={false}
                        isAnimationActive={false}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Time / Depth Mode Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs font-bold uppercase tracking-wider" style={{ color: "var(--ds-text-muted)" }}>
          {t("chart_mode_lbl")}
        </span>
        <div
          className="inline-flex rounded-xl border p-1"
          style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
        >
          {(["time", "depth"] as const).map((mode) => {
            const active = chartMode === mode;
            return (
              <button
                key={mode}
                type="button"
                onClick={() => setChartMode(mode)}
                className="ds-theme-transition rounded-lg px-3.5 py-1.5 text-xs font-semibold cursor-pointer"
                style={{
                  backgroundColor: active ? "var(--ds-accent)" : "transparent",
                  color: active ? "#FFFFFF" : "var(--ds-text-muted)",
                }}
              >
                {mode === "time" ? t("chart_mode_time") : t("chart_mode_depth")}
              </button>
            );
          })}
        </div>
      </div>

      {/* Telemetry / Depth Log Charts */}
      {chartMode === "time" ? (
        <TelemetryCharts points={points} t={t} maxPoints={900} />
      ) : (
        <DepthLogCharts points={points} t={t} />
      )}

      {/* Operational State Distribution */}
      <div
        className="ds-theme-transition rounded-2xl border p-4 sm:p-5 space-y-4"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <h3 className="flex items-center gap-2 text-base font-bold" style={{ color: "var(--ds-text)" }}>
          <PieChart className="h-4 w-4 text-teal-400" />
          <span>{t("states_hdr")}</span>
        </h3>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          <div className="lg:col-span-7 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b" style={{ borderColor: "var(--ds-border)", color: "var(--ds-text-muted)" }}>
                  <th className="py-2 pr-3 font-semibold">{t("col_state")}</th>
                  <th className="py-2 px-3 font-semibold text-right">{t("col_count")}</th>
                  <th className="py-2 px-3 font-semibold text-right">{t("col_dur_s")}</th>
                  <th className="py-2 px-3 font-semibold">{t("col_share")}</th>
                  <th className="py-2 pl-3 font-semibold text-right">{t("col_dur_h")}</th>
                </tr>
              </thead>
              <tbody>
                {[...sortedStates].reverse().map((row) => (
                  <tr key={row.operational_state} className="border-b last:border-none" style={{ borderColor: "var(--ds-border)" }}>
                    <td className="py-2.5 pr-3 font-medium" style={{ color: "var(--ds-text)" }}>
                      <span className="inline-flex items-center gap-2">
                        <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ backgroundColor: row.color }} />
                        <span>
                          {row.label} ({row.operational_state})
                        </span>
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono">{row.sample_count.toLocaleString()}</td>
                    <td className="py-2.5 px-3 text-right font-mono">{row.duration_sec.toFixed(0)}</td>
                    <td className="py-2.5 px-3 min-w-[120px]">
                      <div className="flex items-center gap-2">
                        <div className="h-2 flex-1 rounded-full overflow-hidden bg-slate-500/20">
                          <div
                            className="h-full rounded-full"
                            style={{ width: `${Math.min(100, Math.max(0, row.share_pct))}%`, backgroundColor: row.color }}
                          />
                        </div>
                        <span className="font-mono text-[11px] w-11 text-right">{row.share_pct.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td className="py-2.5 pl-3 text-right font-mono">{row.duration_hours.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="lg:col-span-5 h-[270px] w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sortedStates} layout="vertical" margin={{ top: 8, right: 20, left: 10, bottom: 8 }}>
                <CartesianGrid stroke="var(--ds-chart-grid)" strokeDasharray="3 3" horizontal={false} />
                <XAxis
                  type="number"
                  tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                  stroke="var(--ds-chart-grid)"
                />
                <YAxis
                  type="category"
                  dataKey="label"
                  width={100}
                  tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                  stroke="var(--ds-chart-grid)"
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--ds-tooltip-bg)",
                    borderColor: "var(--ds-tooltip-border)",
                    borderRadius: "10px",
                    fontSize: "12px",
                    color: "var(--ds-text)",
                  }}
                />
                <Bar dataKey="duration_hours" name={t("col_dur_h")} radius={[0, 6, 6, 0]} isAnimationActive={false}>
                  {sortedStates.map((entry) => (
                    <Cell key={entry.operational_state} fill={entry.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
