"use client";

import React from "react";
import { Cpu, Database, FlaskConical, Ruler } from "lucide-react";
import { SemanticBadge } from "@/components/SemanticBadge";

interface HeroBannerProps {
  wellName: string;
  title: string;
  caption: string;
  sourceLabel: string;
  nRows: number;
  modelLabel: string;
  badgeSi: string;
  badgeProto: string;
  summaryTitle: string;
  maxDepthLbl: string;
  maxDepthM: number;
  medMseLbl: string;
  medMseSub: string;
  drillMedianMseMpa: number | null;
  calculatingText: string;
}

export function HeroBanner({
  wellName,
  title,
  caption,
  sourceLabel,
  nRows,
  modelLabel,
  badgeSi,
  badgeProto,
  summaryTitle,
  maxDepthLbl,
  maxDepthM,
  medMseLbl,
  medMseSub,
  drillMedianMseMpa,
  calculatingText,
}: HeroBannerProps) {
  const mseStr =
    drillMedianMseMpa !== null && Number.isFinite(drillMedianMseMpa)
      ? `${drillMedianMseMpa.toFixed(1)} MPa`
      : calculatingText;

  return (
    <section
      className="ds-theme-transition rounded-2xl border p-5 sm:p-6 shadow-sm"
      style={{
        background: "var(--ds-hero-bg)",
        borderColor: "var(--ds-border)",
        boxShadow: "var(--ds-shadow)",
      }}
    >
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-center">
        <div className="xl:col-span-8 space-y-3">
          {/* Eyebrow live pill */}
          <div
            className="inline-flex items-center gap-2 rounded-full border px-3 py-1 text-[11px] font-bold tracking-widest uppercase"
            style={{
              backgroundColor: "rgba(20, 184, 166, 0.12)",
              borderColor: "rgba(20, 184, 166, 0.35)",
              color: "var(--ds-accent)",
            }}
          >
            <span className="ds-live-dot h-2 w-2 rounded-full bg-teal-400" />
            <span>DRILLSENSE • {wellName.toUpperCase()} • PHYSICS-INFORMED AI</span>
          </div>

          <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight" style={{ color: "var(--ds-text)" }}>
            {title}
          </h1>

          <p className="text-xs sm:text-sm leading-relaxed max-w-3xl" style={{ color: "var(--ds-text-muted)" }}>
            {caption}
          </p>

          {/* Semantic colored badges (blue, green, slate, orange) */}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <SemanticBadge tone="blue" icon={<Database className="h-3.5 w-3.5" />}>
              {sourceLabel} ({nRows.toLocaleString()})
            </SemanticBadge>
            <SemanticBadge tone="green" icon={<Cpu className="h-3.5 w-3.5" />}>
              {modelLabel}
            </SemanticBadge>
            <SemanticBadge tone="slate" icon={<Ruler className="h-3.5 w-3.5" />}>
              {badgeSi}
            </SemanticBadge>
            <SemanticBadge tone="orange" icon={<FlaskConical className="h-3.5 w-3.5" />}>
              {badgeProto}
            </SemanticBadge>
          </div>
        </div>

        {/* Well Telemetry Snapshot */}
        <div
          className="xl:col-span-4 ds-theme-transition rounded-xl border p-4 space-y-3"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border)",
          }}
        >
          <p className="text-xs font-bold uppercase tracking-wider" style={{ color: "var(--ds-text-muted)" }}>
            {summaryTitle}
          </p>

          <div className="grid grid-cols-2 xl:grid-cols-1 gap-3">
            <div>
              <p className="text-xs" style={{ color: "var(--ds-text-muted)" }}>
                {maxDepthLbl}
              </p>
              <p className="text-xl font-extrabold tracking-tight" style={{ color: "var(--ds-text)" }}>
                {maxDepthM.toLocaleString(undefined, { maximumFractionDigits: 1, minimumFractionDigits: 1 })} m
              </p>
              <p className="text-[11px] font-medium truncate" style={{ color: "var(--ds-accent)" }}>
                {wellName}
              </p>
            </div>

            <div className="xl:pt-2 xl:border-t" style={{ borderColor: "var(--ds-border)" }}>
              <p className="text-xs" style={{ color: "var(--ds-text-muted)" }}>
                {medMseLbl}
              </p>
              <p className="text-xl font-extrabold tracking-tight" style={{ color: "var(--ds-text)" }}>
                {mseStr}
              </p>
              <p className="text-[11px]" style={{ color: "var(--ds-text-subtle)" }}>
                {medMseSub}
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
