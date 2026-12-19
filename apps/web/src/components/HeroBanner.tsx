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
    <section className="flex flex-col xl:flex-row xl:items-end justify-between gap-5">
      {/* Greeting / Title block matching UI Fry header */}
      <div className="space-y-2.5 max-w-3xl">
        <div
          className="inline-flex items-center gap-2 rounded-full border px-3 py-1 text-[10.5px] font-bold tracking-[0.14em] uppercase"
          style={{
            backgroundColor: "var(--ds-accent-soft)",
            borderColor: "var(--ds-border-strong)",
            color: "var(--ds-accent)",
          }}
        >
          <span
            className="ds-live-dot h-1.5 w-1.5 rounded-full"
            style={{ backgroundColor: "var(--ds-accent)" }}
          />
          <span>{wellName.toUpperCase()} • PHYSICS-INFORMED AI</span>
        </div>

        <h1
          className="text-2xl sm:text-[28px] font-extrabold tracking-tight leading-tight"
          style={{ color: "var(--ds-text)" }}
        >
          {title}
        </h1>

        <p className="text-xs sm:text-[13px] leading-relaxed" style={{ color: "var(--ds-text-muted)" }}>
          {caption}
        </p>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <SemanticBadge tone="blue" icon={<Database className="h-3.5 w-3.5" />}>
            {sourceLabel} ({nRows.toLocaleString("en-US")})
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

      {/* Compact Snapshot Card on the right */}
      <div
        className="ds-theme-transition shrink-0 rounded-2xl border p-4 xl:w-[320px] grid grid-cols-2 gap-4"
        style={{
          backgroundColor: "var(--ds-surface)",
          borderColor: "var(--ds-border)",
        }}
      >
        <div className="col-span-2 flex items-center justify-between">
          <p className="text-[11px] font-semibold uppercase tracking-wider" style={{ color: "var(--ds-text-muted)" }}>
            {summaryTitle}
          </p>
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: "var(--ds-accent)" }} />
        </div>

        <div>
          <p className="text-[11px]" style={{ color: "var(--ds-text-muted)" }}>
            {maxDepthLbl}
          </p>
          <p className="mt-0.5 text-lg font-extrabold tracking-tight font-mono" style={{ color: "var(--ds-text)" }}>
            {maxDepthM.toLocaleString("en-US", { maximumFractionDigits: 1, minimumFractionDigits: 1 })} m
          </p>
        </div>

        <div className="border-l pl-3.5" style={{ borderColor: "var(--ds-border)" }}>
          <p className="text-[11px]" style={{ color: "var(--ds-text-muted)" }}>
            {medMseLbl}
          </p>
          <p className="mt-0.5 text-lg font-extrabold tracking-tight font-mono" style={{ color: "var(--ds-text)" }}>
            {mseStr}
          </p>
          <p className="text-[10px] truncate" style={{ color: "var(--ds-text-subtle)" }}>
            {medMseSub}
          </p>
        </div>
      </div>
    </section>
  );
}
