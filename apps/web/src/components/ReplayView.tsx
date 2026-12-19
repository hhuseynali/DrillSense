"use client";

import React, { useEffect, useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, Pause, Play, RotateCcw } from "lucide-react";
import { TelemetryCharts } from "@/components/TelemetryCharts";
import { formatTemplate } from "@/lib/format";
import type { TelemetryPoint } from "@/types/drillsense";

interface ReplayViewProps {
  points: TelemetryPoint[];
  stateLabels: Record<string, string>;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

function ScadaRadialGauge({
  title,
  value,
  maxVal,
  warnStart,
  critStart,
  unit,
}: {
  title: string;
  value: number;
  maxVal: number;
  warnStart: number;
  critStart: number;
  unit: string;
}) {
  const safeVal = Number.isFinite(value) ? Math.min(Math.max(0, value), maxVal) : 0;
  const pct = maxVal > 0 ? safeVal / maxVal : 0;

  // Semicircle arc math (180 degrees from left to right)
  const r = 68;
  const cx = 90;
  const cy = 84;
  const circumference = Math.PI * r;

  const warnFrac = warnStart / maxVal;
  const critFrac = critStart / maxVal;

  let activeColor = "#9DE47C";
  if (safeVal >= critStart) activeColor = "#F77A7E";
  else if (safeVal >= warnStart) activeColor = "#F4BFA8";

  const arcPath = `M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`;

  return (
    <div
      className="ds-theme-transition rounded-2xl border p-4 flex flex-col items-center justify-center"
      style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
    >
      <p className="text-xs font-bold mb-1 text-center" style={{ color: "var(--ds-text)" }}>
        {title}
      </p>
      <svg viewBox="0 0 180 105" className="w-full max-w-[210px] h-auto overflow-visible">
        {/* Background track */}
        <path d={arcPath} fill="none" stroke="var(--ds-chart-grid)" strokeWidth="14" strokeLinecap="round" />

        {/* Zone highlights */}
        <path
          d={arcPath}
          fill="none"
          stroke="rgba(15, 118, 110, 0.22)"
          strokeWidth="14"
          strokeDasharray={`${circumference * warnFrac} ${circumference}`}
        />
        <path
          d={arcPath}
          fill="none"
          stroke="rgba(217, 119, 6, 0.25)"
          strokeWidth="14"
          strokeDasharray={`${circumference * (critFrac - warnFrac)} ${circumference}`}
          strokeDashoffset={-circumference * warnFrac}
        />
        <path
          d={arcPath}
          fill="none"
          stroke="rgba(220, 38, 38, 0.25)"
          strokeWidth="14"
          strokeDasharray={`${circumference * (1 - critFrac)} ${circumference}`}
          strokeDashoffset={-circumference * critFrac}
        />

        {/* Active value arc */}
        <path
          d={arcPath}
          fill="none"
          stroke={activeColor}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={`${circumference * pct} ${circumference}`}
          style={{ transition: "stroke-dasharray 0.25s ease, stroke 0.25s ease" }}
        />

        <text
          x={cx}
          y={cy - 12}
          textAnchor="middle"
          fontSize="18"
          fontWeight="800"
          fill="var(--ds-text)"
          fontFamily="var(--font-mono)"
        >
          {safeVal.toFixed(1)}
        </text>
        <text x={cx} y={cy + 6} textAnchor="middle" fontSize="11" fontWeight="600" fill="var(--ds-text-muted)">
          {unit}
        </text>
        <text x={cx - r} y={cy + 16} textAnchor="middle" fontSize="9.5" fill="var(--ds-text-subtle)">
          0
        </text>
        <text x={cx + r} y={cy + 16} textAnchor="middle" fontSize="9.5" fill="var(--ds-text-subtle)">
          {maxVal}
        </text>
      </svg>
    </div>
  );
}

export function ReplayView({ points, stateLabels, t }: ReplayViewProps) {
  const nTotal = points.length;
  const [windowLen, setWindowLen] = useState(() => Math.min(300, Math.max(60, nTotal)));
  const [stepSize, setStepSize] = useState(20);
  const [cursor, setCursor] = useState(() => Math.min(300, Math.max(60, nTotal)));
  const [playing, setPlaying] = useState(false);

  const effectiveMin = Math.min(windowLen, nTotal);
  const clampedCursor = Math.min(Math.max(cursor, effectiveMin), nTotal);

  useEffect(() => {
    if (!playing || nTotal < 10) return;
    const timer = setInterval(() => {
      setCursor((prev) => {
        const next = prev + stepSize;
        if (next >= nTotal) {
          setPlaying(false);
          return nTotal;
        }
        return next;
      });
    }, 900);
    return () => clearInterval(timer);
  }, [playing, stepSize, nTotal]);

  const { winPoints, latest } = useMemo(() => {
    const startIdx = Math.max(0, clampedCursor - windowLen);
    const slice = points.slice(startIdx, clampedCursor);
    return {
      winPoints: slice,
      latest: slice[slice.length - 1],
    };
  }, [points, clampedCursor, windowLen]);

  if (nTotal < 10 || !latest) {
    return (
      <div
        className="rounded-2xl border p-6 text-center"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <p className="text-sm font-semibold" style={{ color: "var(--ds-text)" }}>
          {t("replay_few_title")}
        </p>
        <p className="mt-1 text-xs" style={{ color: "var(--ds-text-muted)" }}>
          {t("replay_few")}
        </p>
      </div>
    );
  }

  const startIdx = Math.max(0, clampedCursor - windowLen);
  const isAnom = latest.anomaly_kept;
  const stName = stateLabels[latest.operational_state] ?? latest.operational_state;
  const mseStr =
    latest.mse_mpa !== null && Number.isFinite(latest.mse_mpa) ? `${latest.mse_mpa.toFixed(1)} MPa` : t("none_val");
  const depthStr =
    latest.bit_depth_m !== null && Number.isFinite(latest.bit_depth_m) ? `${latest.bit_depth_m.toFixed(1)} m` : "—";
  const ropVal = latest.rop_m_h !== null && Number.isFinite(latest.rop_m_h) ? latest.rop_m_h.toFixed(1) : "0.0";
  const scoreVal =
    latest.anomaly_score !== null && Number.isFinite(latest.anomaly_score) ? latest.anomaly_score.toFixed(3) : "0.000";

  const bannerBody = formatTemplate(t("banner_body"), {
    ts: latest.timestamp || String(clampedCursor),
    state: stName,
    mse: mseStr,
    score: scoreVal,
  });

  return (
    <div className="space-y-5">
      {/* Controls Bar */}
      <div
        className="ds-theme-transition rounded-2xl border p-4 space-y-4"
        style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
      >
        <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-3 flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPlaying((p) => !p)}
              className="ds-theme-transition flex-1 inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-xs font-bold shadow-sm cursor-pointer"
              style={{
                backgroundColor: playing ? "#F4BFA8" : "var(--ds-accent)",
                color: playing ? "#121316" : "var(--ds-accent-text)",
              }}
            >
              {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
              <span>{t("replay_play")}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setPlaying(false);
                setCursor(effectiveMin);
              }}
              className="ds-theme-transition inline-flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold cursor-pointer"
              style={{
                backgroundColor: "var(--ds-surface-2)",
                borderColor: "var(--ds-border)",
                color: "var(--ds-text)",
              }}
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>{t("replay_reset")}</span>
            </button>
          </div>

          <div className="md:col-span-4 space-y-1">
            <div className="flex justify-between text-xs">
              <span style={{ color: "var(--ds-text-muted)" }}>{t("replay_win")}</span>
              <span className="font-mono font-semibold">{windowLen}</span>
            </div>
            <input
              type="range"
              min={60}
              max={Math.min(1200, nTotal)}
              step={30}
              value={windowLen}
              onChange={(e) => setWindowLen(parseInt(e.target.value, 10))}
              className="w-full cursor-pointer"
              style={{ accentColor: "var(--ds-accent)" }}
            />
          </div>

          <div className="md:col-span-5 space-y-1">
            <div className="flex justify-between text-xs">
              <span style={{ color: "var(--ds-text-muted)" }}>{t("replay_step")}</span>
              <span className="font-mono font-semibold">{stepSize}</span>
            </div>
            <input
              type="range"
              min={5}
              max={100}
              step={5}
              value={stepSize}
              onChange={(e) => setStepSize(parseInt(e.target.value, 10))}
              className="w-full cursor-pointer"
              style={{ accentColor: "var(--ds-peach)" }}
            />
          </div>
        </div>

        {/* Position slider */}
        <div className="space-y-1 pt-1 border-t" style={{ borderColor: "var(--ds-border)" }}>
          <div className="flex justify-between text-xs">
            <span style={{ color: "var(--ds-text-muted)" }}>{t("replay_pos")}</span>
            <span className="font-mono font-semibold">
              {clampedCursor.toLocaleString("en-US")} / {nTotal.toLocaleString("en-US")}
            </span>
          </div>
          <input
            type="range"
            min={effectiveMin}
            max={nTotal}
            step={1}
            value={clampedCursor}
            onChange={(e) => setCursor(parseInt(e.target.value, 10))}
            className="w-full accent-teal-500 cursor-pointer"
          />
        </div>
      </div>

      {/* 4 Live KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[
          { label: t("replay_depth"), value: depthStr, sub: stName },
          { label: t("replay_rop"), value: `${ropVal} m/h`, sub: t("replay_rop_sub") },
          { label: t("replay_mse"), value: mseStr, sub: t("replay_mse_sub") },
          {
            label: t("replay_score"),
            value: scoreVal,
            sub: isAnom ? t("replay_anom") : t("replay_norm"),
            highlight: isAnom ? "text-rose-600 dark:text-[#F77A7E]" : "text-green-700 dark:text-[#9DE47C]",
          },
        ].map((item, i) => (
          <div
            key={i}
            className="ds-theme-transition rounded-2xl border p-4"
            style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
          >
            <p className="text-xs font-medium" style={{ color: "var(--ds-text-muted)" }}>
              {item.label}
            </p>
            <p className="mt-1 text-2xl font-extrabold font-mono" style={{ color: "var(--ds-text)" }}>
              {item.value}
            </p>
            <p className={`mt-0.5 text-xs font-semibold ${item.highlight ?? ""}`} style={!item.highlight ? { color: "var(--ds-text-subtle)" } : undefined}>
              {item.sub}
            </p>
          </div>
        ))}
      </div>

      {/* 3 Radial SCADA Gauges */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <ScadaRadialGauge
          title={t("gauge_wob")}
          value={latest.wob_kn ?? 0}
          maxVal={400}
          warnStart={220}
          critStart={320}
          unit="kN"
        />
        <ScadaRadialGauge
          title={t("gauge_rpm")}
          value={latest.rpm ?? 0}
          maxVal={200}
          warnStart={140}
          critStart={175}
          unit="rpm"
        />
        <ScadaRadialGauge
          title={t("gauge_mse")}
          value={Math.min(latest.mse_mpa ?? 0, 5000)}
          maxVal={5000}
          warnStart={1200}
          critStart={3000}
          unit="MPa"
        />
      </div>

      {/* Normal / Anomaly Status Banner */}
      <div
        className={`ds-theme-transition rounded-2xl border p-4 flex items-start gap-3 ${
          isAnom
            ? "bg-rose-500/12 border-rose-500/40 text-rose-700 dark:text-rose-200"
            : "bg-emerald-500/12 border-emerald-500/40 text-emerald-800 dark:text-emerald-200"
        }`}
      >
        {isAnom ? (
          <AlertTriangle className="h-5 w-5 shrink-0 text-rose-500 mt-0.5" />
        ) : (
          <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-500 mt-0.5" />
        )}
        <div className="space-y-0.5">
          <p className="text-sm font-bold">{isAnom ? t("banner_anom_title") : t("banner_norm_title")}</p>
          <p className="text-xs font-mono opacity-90">{bannerBody}</p>
        </div>
      </div>

      {/* Sliding window charts */}
      <div className="space-y-2">
        <p className="text-xs font-mono" style={{ color: "var(--ds-text-muted)" }}>
          {formatTemplate(t("replay_win_cap"), { s: startIdx.toLocaleString("en-US"), e: clampedCursor.toLocaleString("en-US") })}
        </p>
        <TelemetryCharts points={winPoints} t={t} maxPoints={600} />
      </div>
    </div>
  );
}
