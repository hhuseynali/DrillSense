"use client";

import React, { useMemo, useState } from "react";
import { Area, AreaChart, ResponsiveContainer } from "recharts";
import { ArrowRight, GitMerge, PieChart, TrendingDown, TrendingUp } from "lucide-react";
import { DepthLogCharts, TelemetryCharts } from "@/components/TelemetryCharts";
import { STATE_COLORS } from "@/lib/constants";
import { buildSparkline, formatTemplate } from "@/lib/format";
import type { AnalyzeResponse, TelemetryPoint, ThemeMode } from "@/types/drillsense";

interface OverviewViewProps {
  data: AnalyzeResponse;
  points: TelemetryPoint[];
  stateLabels: Record<string, string>;
  theme: ThemeMode;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

const CAPSULE_PALETTE_DARK = ["#F4BFA8", "#E2E8A4", "#F77A7E", "#9DE47C", "#E2E8A4", "#F4BFA8"];
const CAPSULE_PALETTE_LIGHT = ["#EA580C", "#CA8A04", "#E11D48", "#16A34A", "#CA8A04", "#EA580C"];

const RING_PALETTE_DARK = ["#F77A7E", "#F4BFA8", "#E2E8A4", "#9DE47C"];
const RING_PALETTE_LIGHT = ["#E11D48", "#EA580C", "#CA8A04", "#16A34A"];

function formatCompact(n: number): string {
  if (!Number.isFinite(n)) return "0";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}k`;
  return n.toLocaleString("en-US");
}

/** UI Fry-style Concentric Radial Gauge (4 open rounded-cap arcs with endpoint dots) */
function ConcentricStateGauge({
  totalSamples,
  states,
  palette,
  trackColor,
  subtitle,
}: {
  totalSamples: number;
  states: Array<{ key: string; label: string; share_pct: number; duration_hours: number }>;
  palette: string[];
  trackColor: string;
  subtitle: string;
}) {
  const cx = 110;
  const cy = 110;
  const radii = [92, 77, 62, 47];
  const top4 = states.slice(0, 4);
  const maxSweep = 270; // degrees
  const startDeg = 135; // bottom-left start

  const polar = (r: number, deg: number) => {
    const rad = ((deg - 0) * Math.PI) / 180;
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
  };

  const describeArc = (r: number, startAngle: number, endAngle: number) => {
    const clampedEnd = Math.max(startAngle + 4, endAngle);
    const start = polar(r, startAngle);
    const end = polar(r, clampedEnd);
    const largeArc = clampedEnd - startAngle > 180 ? 1 : 0;
    return `M ${start.x} ${start.y} A ${r} ${r} 0 ${largeArc} 1 ${end.x} ${end.y}`;
  };

  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 220 220" className="w-full max-w-[220px] h-auto">
        {radii.map((r, i) => {
          const st = top4[i];
          const color = palette[i % palette.length];
          const pct = st ? Math.min(100, Math.max(8, st.share_pct)) : 0;
          const endDeg = startDeg + (maxSweep * pct) / 100;
          const tip = polar(r, Math.max(startDeg + 4, endDeg));
          return (
            <g key={r}>
              <path
                d={describeArc(r, startDeg, startDeg + maxSweep)}
                fill="none"
                stroke={trackColor}
                strokeWidth="7.5"
                strokeLinecap="round"
              />
              {st && (
                <>
                  <path
                    d={describeArc(r, startDeg, endDeg)}
                    fill="none"
                    stroke={color}
                    strokeWidth="7.5"
                    strokeLinecap="round"
                    style={{ transition: "all 0.45s cubic-bezier(0.22, 1, 0.36, 1)" }}
                  />
                  <circle cx={tip.x} cy={tip.y} r="4.8" fill={color} />
                  <circle cx={tip.x} cy={tip.y} r="2" fill="var(--ds-surface)" />
                </>
              )}
            </g>
          );
        })}

        <text
          x={cx}
          y={cy + 4}
          textAnchor="middle"
          fontSize="24"
          fontWeight="800"
          fill="var(--ds-text)"
          fontFamily="var(--font-sans)"
        >
          {formatCompact(totalSamples)}
        </text>
        <text
          x={cx}
          y={cy + 20}
          textAnchor="middle"
          fontSize="9.5"
          fontWeight="600"
          letterSpacing="0.06em"
          fill="var(--ds-text-muted)"
          fontFamily="var(--font-sans)"
        >
          {subtitle}
        </text>
      </svg>

      {/* 2x2 colored dot legend */}
      <div className="mt-2 grid w-full grid-cols-2 gap-x-4 gap-y-2.5 text-xs">
        {top4.map((st, i) => (
          <div key={st.key} className="flex items-center justify-between gap-1.5 min-w-0">
            <span className="flex items-center gap-2 min-w-0">
              <span
                className="h-2.5 w-2.5 rounded-full shrink-0"
                style={{ backgroundColor: palette[i % palette.length] }}
              />
              <span className="truncate font-medium" style={{ color: "var(--ds-text-muted)" }}>
                {st.label}
              </span>
            </span>
            <span className="font-mono text-[11px] font-semibold shrink-0" style={{ color: "var(--ds-text)" }}>
              {st.share_pct.toFixed(0)}%
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function OverviewView({ data, points, stateLabels, theme, t }: OverviewViewProps) {
  const [chartMode, setChartMode] = useState<"time" | "depth">("time");
  const isLight = theme === "light";
  const m = data.metrics;

  const palette = isLight ? CAPSULE_PALETTE_LIGHT : CAPSULE_PALETTE_DARK;
  const ringPalette = isLight ? RING_PALETTE_LIGHT : RING_PALETTE_DARK;

  const kpis = useMemo(() => {
    const ropSpark = buildSparkline(data.telemetry?.rop_m_h ?? []);
    const scoreSpark = buildSparkline(data.telemetry?.anomaly_score ?? []);
    const mseSpark = buildSparkline(data.telemetry?.mse_mpa ?? []);

    const alertRate = Number(m.alert_rate_pct ?? 0);
    const drillRate = Number(m.drilling_alert_rate_pct ?? 0);

    return [
      {
        label: t("kpi_samples"),
        value: formatCompact(Number(m.n_rows ?? 0)),
        rawValue: Number(m.n_rows ?? 0).toLocaleString("en-US"),
        delta: data.model_key.toUpperCase(),
        positive: true,
        sub: formatTemplate(t("kpi_mode_sub"), { mode: data.model_key.toUpperCase() }),
        spark: ropSpark,
        color: isLight ? "#16A34A" : "#89B873",
      },
      {
        label: t("kpi_alerts"),
        value: Number(m.n_alerts ?? 0).toLocaleString("en-US"),
        rawValue: Number(m.n_alerts ?? 0).toLocaleString("en-US"),
        delta: `${alertRate.toFixed(1)}%`,
        positive: alertRate <= 5.5,
        sub: formatTemplate(t("kpi_rate_sub"), { pct: alertRate.toFixed(2) }),
        spark: scoreSpark,
        color: isLight ? "#E11D48" : "#F77A7E",
      },
      {
        label: t("kpi_drill_alerts"),
        value: Number(m.drilling_alerts ?? 0).toLocaleString("en-US"),
        rawValue: Number(m.drilling_alerts ?? 0).toLocaleString("en-US"),
        delta: `${drillRate.toFixed(1)}%`,
        positive: drillRate <= 5.5,
        sub: formatTemplate(t("kpi_drill_sub"), { pct: drillRate.toFixed(2) }),
        spark: mseSpark,
        color: isLight ? "#CA8A04" : "#B8BD7E",
      },
      {
        label: t("kpi_events"),
        value: Number(m.n_events ?? 0).toLocaleString("en-US"),
        rawValue: Number(m.n_events ?? 0).toLocaleString("en-US"),
        delta: `${Number(m.median_event_dur_sec ?? 0).toFixed(0)}s`,
        positive: true,
        sub: formatTemplate(t("kpi_dur_sub"), { dur: Number(m.median_event_dur_sec ?? 0).toFixed(0) }),
        spark: scoreSpark,
        color: isLight ? "#EA580C" : "#F4BFA8",
      },
    ];
  }, [data, m, t, isLight]);

  // Sort states descending for radial gauge & capsule bars
  const descendingStates = useMemo(() => {
    const colorMap: Record<string, string> = isLight
      ? {
          drilling: "#16A34A",
          circulating: "#CA8A04",
          tripping: "#EA580C",
          connection: "#E11D48",
          idle: "#64748B",
          unknown: "#B45309",
        }
      : STATE_COLORS;

    return [...(data.state_summary ?? [])]
      .sort((a, b) => b.duration_hours - a.duration_hours)
      .map((s) => ({
        ...s,
        key: s.operational_state,
        label: stateLabels[s.operational_state] ?? s.operational_state,
        color: colorMap[s.operational_state] ?? "#8E929B",
      }));
  }, [data.state_summary, stateLabels, isLight]);

  // Binned anomaly-score intensity (7 vertical floating pill bars — UI Fry "Viewers" card)
  const anomalyBins = useMemo(() => {
    const scores = data.telemetry?.anomaly_score ?? [];
    const nBins = 7;
    if (scores.length === 0) return [];
    const size = Math.max(1, Math.floor(scores.length / nBins));
    const bins: Array<{ label: string; value: number; color: string }> = [];
    const colors = isLight
      ? ["#E11D48", "#EA580C", "#CA8A04", "#16A34A", "#E11D48", "#EA580C", "#CA8A04"]
      : ["#F77A7E", "#F4BFA8", "#E2E8A4", "#9DE47C", "#F77A7E", "#F4BFA8", "#E2E8A4"];

    let maxVal = 0.001;
    const rawVals: number[] = [];
    for (let i = 0; i < nBins; i++) {
      const start = i * size;
      const end = i === nBins - 1 ? scores.length : Math.min(scores.length, (i + 1) * size);
      const slice = scores.slice(start, end).filter((v): v is number => v !== null && Number.isFinite(v));
      const mean = slice.length > 0 ? slice.reduce((acc, v) => acc + v, 0) / slice.length : 0;
      rawVals.push(mean);
      if (mean > maxVal) maxVal = mean;
    }

    for (let i = 0; i < nBins; i++) {
      const pct = Math.max(16, Math.min(100, (rawVals[i] / maxVal) * 100));
      bins.push({
        label: `B${i + 1}`,
        value: pct,
        color: colors[i % colors.length],
      });
    }
    return bins;
  }, [data.telemetry?.anomaly_score, isLight]);

  const maxDurHours = useMemo(() => {
    const vals = descendingStates.map((s) => s.duration_hours);
    return Math.max(1, ...vals);
  }, [descendingStates]);

  const top3States = descendingStates.slice(0, 3);
  const top3Total = Math.max(
    1,
    top3States.reduce((sum, s) => sum + s.share_pct, 0)
  );

  return (
    <div className="space-y-6">
      {/* Signature UI Fry 68% / 32% 2-column grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* LEFT COLUMN (xl:col-span-8) */}
        <div className="xl:col-span-8 space-y-5">
          {/* 4 KPI Sparkline Cards (UI Fry style) */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
            {kpis.map((kpi, idx) => {
              const sparkData = kpi.spark.map((v, i) => ({ i, v }));
              const deltaColor = kpi.positive
                ? isLight
                  ? "#16A34A"
                  : "#6BD968"
                : isLight
                  ? "#E11D48"
                  : "#F77A7E";
              return (
                <div
                  key={idx}
                  title={`${kpi.label}: ${kpi.rawValue}`}
                  className="ds-theme-transition rounded-2xl border p-4 flex flex-col justify-between min-h-[154px] hover:-translate-y-0.5"
                  style={{
                    backgroundColor: "var(--ds-surface)",
                    borderColor: "var(--ds-border)",
                  }}
                >
                  <div>
                    <p
                      className="text-[11.5px] font-medium leading-snug line-clamp-2 min-h-[2.1em]"
                      style={{ color: "var(--ds-text-muted)" }}
                    >
                      {kpi.label}
                    </p>
                    <div className="mt-1.5 flex items-baseline justify-between gap-1.5 flex-wrap">
                      <p
                        className="text-xl sm:text-[24px] leading-none font-extrabold tracking-tight font-mono"
                        style={{ color: "var(--ds-text)" }}
                      >
                        {kpi.value}
                      </p>
                      <span
                        className="inline-flex items-center gap-0.5 text-[10.5px] font-bold font-mono shrink-0"
                        style={{ color: deltaColor }}
                      >
                        <span>{kpi.delta}</span>
                        {kpi.positive ? (
                          <TrendingUp className="h-3 w-3" />
                        ) : (
                          <TrendingDown className="h-3 w-3" />
                        )}
                      </span>
                    </div>
                    <p className="mt-1.5 text-[10.5px] font-medium truncate" style={{ color: "var(--ds-text-subtle)" }}>
                      {kpi.sub}
                    </p>
                  </div>

                  {sparkData.length > 1 && (
                    <div className="mt-2.5 h-11 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <AreaChart data={sparkData} margin={{ top: 3, right: 0, left: 0, bottom: 0 }}>
                          <defs>
                            <linearGradient id={`uifrySpark-${idx}`} x1="0" y1="0" x2="0" y2="1">
                              <stop offset="0%" stopColor={kpi.color} stopOpacity={isLight ? 0.28 : 0.34} />
                              <stop offset="100%" stopColor={kpi.color} stopOpacity={0.0} />
                            </linearGradient>
                          </defs>
                          <Area
                            type="monotone"
                            dataKey="v"
                            stroke={kpi.color}
                            strokeWidth={1.75}
                            fill={`url(#uifrySpark-${idx})`}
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

          {/* Capsule-Track Vertical Bar Chart (UI Fry "Traffic Channel" style) */}
          <div
            className="ds-theme-transition rounded-2xl border p-5 space-y-5"
            style={{
              backgroundColor: "var(--ds-surface)",
              borderColor: "var(--ds-border)",
            }}
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <PieChart className="h-4 w-4" style={{ color: "var(--ds-accent)" }} />
                <h3 className="text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
                  {t("states_hdr")}
                </h3>
              </div>
              <span
                className="rounded-lg border px-2.5 py-1 text-[11px] font-semibold font-mono"
                style={{
                  backgroundColor: "var(--ds-surface-2)",
                  borderColor: "var(--ds-border)",
                  color: "var(--ds-text-muted)",
                }}
              >
                {t("col_dur_h")}
              </span>
            </div>

            {/* Capsule vertical bars with bright top cap stroke */}
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-3 sm:gap-5 pt-2">
              {descendingStates.slice(0, 6).map((st, idx) => {
                const fillPct = Math.max(10, Math.min(100, (st.duration_hours / maxDurHours) * 100));
                const barColor = palette[idx % palette.length];
                return (
                  <div key={st.key} className="flex flex-col items-center gap-2 group">
                    <span
                      className="text-[11px] font-mono font-semibold"
                      style={{ color: "var(--ds-text-muted)" }}
                    >
                      {st.duration_hours.toFixed(1)}h
                    </span>
                    <div
                      className="relative w-full max-w-[46px] h-[165px] rounded-t-xl rounded-b-md overflow-hidden flex items-end"
                      style={{ backgroundColor: "var(--ds-track)" }}
                      title={`${st.label}: ${st.duration_hours.toFixed(2)} h (${st.share_pct.toFixed(1)}%)`}
                    >
                      <div
                        className="w-full rounded-t-lg relative transition-all duration-500"
                        style={{
                          height: `${fillPct}%`,
                          backgroundColor: barColor,
                        }}
                      >
                        <div
                          className="absolute inset-x-0 top-0 h-[3px] rounded-full"
                          style={{ backgroundColor: isLight ? "rgba(255,255,255,0.75)" : "#FFFFFF", opacity: 0.72 }}
                        />
                      </div>
                    </div>
                    <span
                      className="text-[11px] font-medium truncate max-w-full text-center"
                      style={{ color: "var(--ds-text-muted)" }}
                    >
                      {st.label}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* RIGHT COLUMN (xl:col-span-4) — 3 stacked UI Fry widgets */}
        <div className="xl:col-span-4 space-y-5">
          {/* 1. Concentric Radial Gauge Card */}
          <div
            className="ds-theme-transition rounded-2xl border p-5 space-y-2"
            style={{
              backgroundColor: "var(--ds-surface)",
              borderColor: "var(--ds-border)",
            }}
          >
            <h3 className="text-sm font-bold" style={{ color: "var(--ds-text)" }}>
              {t("kpi_samples")}
            </h3>
            <ConcentricStateGauge
              totalSamples={Number(m.n_rows ?? 0)}
              states={descendingStates}
              palette={ringPalette}
              trackColor={isLight ? "rgba(18, 19, 22, 0.06)" : "rgba(255, 255, 255, 0.06)"}
              subtitle={data.model_key.toUpperCase()}
            />
          </div>

          {/* 2. Segmented Pill Progress Card ("Views From Devices" style) */}
          <div
            className="ds-theme-transition rounded-2xl border p-5 space-y-4"
            style={{
              backgroundColor: "var(--ds-surface)",
              borderColor: "var(--ds-border)",
            }}
          >
            <h3 className="text-sm font-bold" style={{ color: "var(--ds-text)" }}>
              {t("col_share")}
            </h3>
            <div
              className="flex h-3.5 w-full overflow-hidden rounded-full p-0.5 gap-0.5"
              style={{ backgroundColor: "var(--ds-track)" }}
            >
              {top3States.map((st, idx) => (
                <div
                  key={st.key}
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${(st.share_pct / top3Total) * 100}%`,
                    backgroundColor: ringPalette[idx % ringPalette.length],
                  }}
                  title={`${st.label}: ${st.share_pct.toFixed(1)}%`}
                />
              ))}
            </div>
            <div className="grid grid-cols-3 gap-2 text-[11px]">
              {top3States.map((st, idx) => (
                <div key={st.key} className="space-y-0.5 min-w-0">
                  <div className="flex items-center gap-1.5">
                    <span
                      className="h-2 w-2 rounded-full shrink-0"
                      style={{ backgroundColor: ringPalette[idx % ringPalette.length] }}
                    />
                    <span className="truncate font-medium" style={{ color: "var(--ds-text-muted)" }}>
                      {st.label}
                    </span>
                  </div>
                  <p className="pl-3.5 font-mono font-bold" style={{ color: "var(--ds-text)" }}>
                    {st.share_pct.toFixed(1)}%
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* 3. Vertical Floating Pill Bars Card ("Viewers" style — anomaly score intensity) */}
          <div
            className="ds-theme-transition rounded-2xl border p-5 space-y-4"
            style={{
              backgroundColor: "var(--ds-surface)",
              borderColor: "var(--ds-border)",
            }}
          >
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold" style={{ color: "var(--ds-text)" }}>
                {t("replay_score")}
              </h3>
              <span className="text-[11px] font-mono font-semibold" style={{ color: "var(--ds-accent)" }}>
                {t("kpi_alerts")}: {Number(m.n_alerts ?? 0).toLocaleString("en-US")}
              </span>
            </div>

            <div className="flex h-[96px] items-end justify-between gap-2 px-1">
              {anomalyBins.map((b) => (
                <div key={b.label} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                  <div
                    className="w-2.5 sm:w-3 rounded-full transition-all duration-500"
                    style={{
                      height: `${b.value}%`,
                      backgroundColor: b.color,
                    }}
                  />
                  <span className="text-[10px] font-mono" style={{ color: "var(--ds-text-subtle)" }}>
                    {b.label}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Detected Columns & Units Mapping Preview (uploaded files) */}
      {data.source_key === "src_uploaded" && (data.ingestion?.detected_columns?.length ?? 0) > 0 && (
        <div
          className="ds-theme-transition rounded-2xl border p-4 sm:p-5 space-y-3"
          style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="flex items-center gap-2 text-sm font-bold" style={{ color: "var(--ds-text)" }}>
              <GitMerge className="h-4 w-4" style={{ color: "var(--ds-accent)" }} />
              <span>{t("mapping_hdr")}</span>
            </h3>
            <div className="flex items-center gap-2 text-[11px] font-mono">
              {data.ingestion?.file_format && (
                <span
                  className="rounded-full border px-2.5 py-0.5 font-bold uppercase"
                  style={{
                    backgroundColor: "var(--ds-accent-soft)",
                    borderColor: "var(--ds-border-strong)",
                    color: "var(--ds-accent)",
                  }}
                >
                  {data.ingestion.file_format}
                </span>
              )}
              {(data.ingestion?.unmapped_columns?.length ?? 0) > 0 && (
                <span style={{ color: "var(--ds-text-muted)" }}>
                  {t("mapping_unmapped")}: {data.ingestion?.unmapped_columns?.length}
                </span>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            {data.ingestion?.detected_columns.map((col, idx) => (
              <span
                key={`${col.raw_column}-${idx}`}
                className="inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1 text-[11px] font-mono"
                style={{
                  backgroundColor: "var(--ds-surface-2)",
                  borderColor: "var(--ds-border)",
                  color: "var(--ds-text)",
                }}
              >
                <span className="font-semibold">{col.raw_column}</span>
                <ArrowRight className="h-3 w-3 shrink-0" style={{ color: "var(--ds-accent)" }} />
                <span style={{ color: "var(--ds-accent)" }}>{col.target_si}</span>
                <span style={{ color: "var(--ds-text-muted)" }}>[{col.source_unit}]</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Inline Header Underline Tabs for Timeline vs Wellbore Depth Log (UI Fry Hotline | Balance | Total style) */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b pb-1" style={{ borderColor: "var(--ds-border)" }}>
        <div className="flex items-center gap-6">
          {(["time", "depth"] as const).map((mode) => {
            const active = chartMode === mode;
            return (
              <button
                key={mode}
                type="button"
                onClick={() => setChartMode(mode)}
                className="relative pb-2.5 text-xs sm:text-sm font-bold transition-colors cursor-pointer"
                style={{ color: active ? "var(--ds-text)" : "var(--ds-text-muted)" }}
              >
                {mode === "time" ? t("chart_mode_time") : t("chart_mode_depth")}
                {active && (
                  <span
                    className="absolute inset-x-0 -bottom-[5px] h-[2.5px] rounded-full"
                    style={{ backgroundColor: "var(--ds-accent)" }}
                  />
                )}
              </button>
            );
          })}
        </div>
        <span className="pb-2 text-[11px] font-semibold uppercase tracking-wider" style={{ color: "var(--ds-text-subtle)" }}>
          {t("chart_mode_lbl")}
        </span>
      </div>

      {/* Telemetry / Depth Log Charts */}
      {chartMode === "time" ? (
        <TelemetryCharts points={points} theme={theme} t={t} maxPoints={900} />
      ) : (
        <DepthLogCharts points={points} theme={theme} t={t} />
      )}

      {/* Full Operational State Summary Table */}
      <div
        className="ds-theme-transition rounded-2xl border p-5 space-y-4"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <h3 className="flex items-center gap-2 text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
          <PieChart className="h-4 w-4" style={{ color: "var(--ds-accent)" }} />
          <span>{t("states_hdr")}</span>
        </h3>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b" style={{ borderColor: "var(--ds-border)", color: "var(--ds-text-muted)" }}>
                <th className="py-2.5 pr-3 font-semibold">{t("col_state")}</th>
                <th className="py-2.5 px-3 font-semibold text-right">{t("col_count")}</th>
                <th className="py-2.5 px-3 font-semibold text-right">{t("col_dur_s")}</th>
                <th className="py-2.5 px-3 font-semibold">{t("col_share")}</th>
                <th className="py-2.5 pl-3 font-semibold text-right">{t("col_dur_h")}</th>
              </tr>
            </thead>
            <tbody>
              {descendingStates.map((row) => (
                <tr key={row.operational_state} className="border-b last:border-none" style={{ borderColor: "var(--ds-border)" }}>
                  <td className="py-2.5 pr-3 font-medium" style={{ color: "var(--ds-text)" }}>
                    <span className="inline-flex items-center gap-2">
                      <span className="h-2.5 w-2.5 rounded-full shrink-0" style={{ backgroundColor: row.color }} />
                      <span>
                        {row.label} ({row.operational_state})
                      </span>
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono">{row.sample_count.toLocaleString("en-US")}</td>
                  <td className="py-2.5 px-3 text-right font-mono">{row.duration_sec.toFixed(0)}</td>
                  <td className="py-2.5 px-3 min-w-[140px]">
                    <div className="flex items-center gap-2">
                      <div className="h-2 flex-1 rounded-full overflow-hidden" style={{ backgroundColor: "var(--ds-track)" }}>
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
      </div>
    </div>
  );
}
