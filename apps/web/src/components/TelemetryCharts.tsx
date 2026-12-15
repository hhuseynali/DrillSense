"use client";

import React, { useMemo } from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { Activity, Gauge, Ruler, Zap } from "lucide-react";
import { downsampleArray } from "@/lib/format";
import type { TelemetryPoint } from "@/types/drillsense";

interface TelemetryChartsProps {
  points: TelemetryPoint[];
  t: (key: string) => string;
  maxPoints?: number;
}

function CustomTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: Array<{ name?: string; value?: number | string; color?: string }>;
  label?: string;
}) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div
      className="rounded-xl border px-3 py-2 text-xs shadow-lg backdrop-blur-md"
      style={{
        backgroundColor: "var(--ds-tooltip-bg)",
        borderColor: "var(--ds-tooltip-border)",
        color: "var(--ds-text)",
      }}
    >
      {label && (
        <p className="mb-1 font-mono text-[11px] font-semibold" style={{ color: "var(--ds-text-muted)" }}>
          {label}
        </p>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => (
          <div key={idx} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color ?? "#38bdf8" }} />
              <span style={{ color: "var(--ds-text-muted)" }}>{entry.name}:</span>
            </span>
            <span className="font-mono font-semibold">
              {typeof entry.value === "number" ? entry.value.toFixed(2) : entry.value}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function TelemetryCharts({ points, t, maxPoints = 900 }: TelemetryChartsProps) {
  const chartData = useMemo(() => {
    const sampled = downsampleArray(points, maxPoints);
    return sampled.map((p) => ({
      ...p,
      mse_pos: p.mse_mpa !== null && p.mse_mpa > 0 ? p.mse_mpa : null,
      mse_anom_pos: p.mse_anomaly_mpa !== null && p.mse_anomaly_mpa > 0 ? p.mse_anomaly_mpa : null,
    }));
  }, [points, maxPoints]);

  return (
    <div className="space-y-4">
      {/* Surface Torque */}
      <div
        className="ds-theme-transition rounded-2xl border p-4 sm:p-5"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <div className="mb-3">
          <h3 className="flex items-center gap-2 text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
            <Gauge className="h-4 w-4 text-sky-400" />
            <span>{t("torque_hdr")}</span>
          </h3>
          <p className="mt-0.5 text-xs" style={{ color: "var(--ds-text-muted)" }}>
            {t("torque_cap")}
          </p>
        </div>
        <div className="h-[270px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <CartesianGrid stroke="var(--ds-chart-grid)" strokeDasharray="3 3" />
              <XAxis
                dataKey="shortTime"
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                minTickGap={36}
                stroke="var(--ds-chart-grid)"
              />
              <YAxis
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                stroke="var(--ds-chart-grid)"
                label={{
                  value: t("torque_y"),
                  angle: -90,
                  position: "insideLeft",
                  style: { fill: "var(--ds-chart-text)", fontSize: 11 },
                }}
              />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12, color: "var(--ds-chart-text)" }} />
              <Line
                type="monotone"
                dataKey="torque_knm"
                name={t("torque_leg_act")}
                stroke="#0284C7"
                strokeWidth={1.8}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="torque_expected_knm"
                name={t("torque_leg_exp")}
                stroke="#059669"
                strokeWidth={1.6}
                strokeDasharray="5 4"
                dot={false}
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Rate of Penetration (ROP) */}
      <div
        className="ds-theme-transition rounded-2xl border p-4 sm:p-5"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <div className="mb-3">
          <h3 className="flex items-center gap-2 text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
            <Activity className="h-4 w-4 text-violet-400" />
            <span>{t("rop_hdr")}</span>
          </h3>
          <p className="mt-0.5 text-xs" style={{ color: "var(--ds-text-muted)" }}>
            {t("rop_cap")}
          </p>
        </div>
        <div className="h-[270px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <CartesianGrid stroke="var(--ds-chart-grid)" strokeDasharray="3 3" />
              <XAxis
                dataKey="shortTime"
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                minTickGap={36}
                stroke="var(--ds-chart-grid)"
              />
              <YAxis
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                stroke="var(--ds-chart-grid)"
                label={{
                  value: t("rop_y"),
                  angle: -90,
                  position: "insideLeft",
                  style: { fill: "var(--ds-chart-text)", fontSize: 11 },
                }}
              />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12, color: "var(--ds-chart-text)" }} />
              <Line
                type="monotone"
                dataKey="rop_m_h"
                name={t("rop_leg_act")}
                stroke="#7C3AED"
                strokeWidth={1.8}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="rop_expected_m_h"
                name={t("torque_leg_exp")}
                stroke="#EA580C"
                strokeWidth={1.6}
                strokeDasharray="5 4"
                dot={false}
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Surface MSE Proxy + Anomaly Markers */}
      <div
        className="ds-theme-transition rounded-2xl border p-4 sm:p-5"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <div className="mb-3">
          <h3 className="flex items-center gap-2 text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
            <Zap className="h-4 w-4 text-teal-400" />
            <span>{t("mse_hdr")}</span>
          </h3>
          <p className="mt-0.5 text-xs" style={{ color: "var(--ds-text-muted)" }}>
            {t("mse_cap")}
          </p>
        </div>
        <div className="h-[290px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={chartData} margin={{ top: 8, right: 16, left: 4, bottom: 8 }}>
              <defs>
                <linearGradient id="mseAreaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#0F766E" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#0F766E" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="var(--ds-chart-grid)" strokeDasharray="3 3" />
              <XAxis
                dataKey="shortTime"
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                minTickGap={36}
                stroke="var(--ds-chart-grid)"
              />
              <YAxis
                scale="log"
                domain={["auto", "auto"]}
                allowDataOverflow
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                stroke="var(--ds-chart-grid)"
                label={{
                  value: t("mse_y"),
                  angle: -90,
                  position: "insideLeft",
                  style: { fill: "var(--ds-chart-text)", fontSize: 11 },
                }}
              />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12, color: "var(--ds-chart-text)" }} />
              <Area
                type="monotone"
                dataKey="mse_pos"
                name={t("mse_leg")}
                stroke="#0F766E"
                strokeWidth={1.8}
                fill="url(#mseAreaGrad)"
                dot={false}
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="mse_anom_pos"
                name={t("anom_leg")}
                stroke="transparent"
                dot={{ r: 4, fill: "#DC2626", stroke: "#FCA5A5", strokeWidth: 1 }}
                activeDot={{ r: 6, fill: "#DC2626" }}
                connectNulls={false}
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}

export function DepthLogCharts({ points, t }: { points: TelemetryPoint[]; t: (key: string) => string }) {
  const { normalPts, anomPts } = useMemo(() => {
    const drill = points.filter(
      (p) => p.operational_state === "drilling" && p.hole_depth_m !== null && Number.isFinite(p.hole_depth_m)
    );
    const sampled = downsampleArray(drill, 800);
    const norm = sampled.filter((p) => !p.anomaly_kept);
    const anom = drill.filter((p) => p.anomaly_kept);
    return { normalPts: norm, anomPts: anom };
  }, [points]);

  if (normalPts.length + anomPts.length < 10) {
    return (
      <div
        className="rounded-2xl border p-6 text-center"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <p className="text-sm font-semibold" style={{ color: "var(--ds-text)" }}>
          {t("depth_few_title")}
        </p>
        <p className="mt-1 text-xs" style={{ color: "var(--ds-text-muted)" }}>
          {t("depth_few")}
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      {/* ROP vs Depth */}
      <div
        className="ds-theme-transition rounded-2xl border p-4 sm:p-5"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <div className="mb-3">
          <h3 className="flex items-center gap-2 text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
            <Ruler className="h-4 w-4 text-violet-400" />
            <span>{t("depth_rop_hdr")}</span>
          </h3>
          <p className="mt-0.5 text-xs" style={{ color: "var(--ds-text-muted)" }}>
            {t("depth_rop_cap")}
          </p>
        </div>
        <div className="h-[440px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 16, left: 10, bottom: 20 }}>
              <CartesianGrid stroke="var(--ds-chart-grid)" strokeDasharray="3 3" />
              <XAxis
                type="number"
                dataKey="rop_m_h"
                name={t("rop_y")}
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                stroke="var(--ds-chart-grid)"
                label={{
                  value: t("rop_y"),
                  position: "insideBottom",
                  offset: -10,
                  style: { fill: "var(--ds-chart-text)", fontSize: 11 },
                }}
              />
              <YAxis
                type="number"
                dataKey="hole_depth_m"
                name={t("depth_y")}
                reversed
                domain={["auto", "auto"]}
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                stroke="var(--ds-chart-grid)"
                label={{
                  value: t("depth_y"),
                  angle: -90,
                  position: "insideLeft",
                  style: { fill: "var(--ds-chart-text)", fontSize: 11 },
                }}
              />
              <ZAxis range={[22, 22]} />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12, paddingTop: 12 }} />
              <Scatter name={t("rop_leg_act")} data={normalPts} fill="#7C3AED" fillOpacity={0.65} isAnimationActive={false} />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* MSE vs Depth */}
      <div
        className="ds-theme-transition rounded-2xl border p-4 sm:p-5"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <div className="mb-3">
          <h3 className="flex items-center gap-2 text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
            <Zap className="h-4 w-4 text-teal-400" />
            <span>{t("depth_mse_hdr")}</span>
          </h3>
          <p className="mt-0.5 text-xs" style={{ color: "var(--ds-text-muted)" }}>
            {t("depth_mse_cap")}
          </p>
        </div>
        <div className="h-[440px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 10, right: 16, left: 10, bottom: 20 }}>
              <CartesianGrid stroke="var(--ds-chart-grid)" strokeDasharray="3 3" />
              <XAxis
                type="number"
                dataKey="mse_mpa"
                name={t("depth_mse_x")}
                scale="log"
                domain={["auto", "auto"]}
                allowDataOverflow
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                stroke="var(--ds-chart-grid)"
                label={{
                  value: t("depth_mse_x"),
                  position: "insideBottom",
                  offset: -10,
                  style: { fill: "var(--ds-chart-text)", fontSize: 11 },
                }}
              />
              <YAxis
                type="number"
                dataKey="hole_depth_m"
                name={t("depth_y")}
                reversed
                domain={["auto", "auto"]}
                tick={{ fill: "var(--ds-chart-text)", fontSize: 11 }}
                stroke="var(--ds-chart-grid)"
                label={{
                  value: t("depth_y"),
                  angle: -90,
                  position: "insideLeft",
                  style: { fill: "var(--ds-chart-text)", fontSize: 11 },
                }}
              />
              <ZAxis range={[22, 42]} />
              <Tooltip content={<CustomTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12, paddingTop: 12 }} />
              <Scatter name={t("depth_norm_leg")} data={normalPts} fill="#0F766E" fillOpacity={0.6} isAnimationActive={false} />
              {anomPts.length > 0 && (
                <Scatter
                  name={t("anom_leg")}
                  data={anomPts}
                  fill="#DC2626"
                  shape="diamond"
                  isAnimationActive={false}
                />
              )}
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
