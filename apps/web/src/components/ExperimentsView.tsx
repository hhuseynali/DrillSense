"use client";

import React from "react";
import { ChevronDown, FlaskConical, GitMerge, Microscope, ShieldCheck } from "lucide-react";
import type { AnalyzeResponse, ExperimentsResponse } from "@/types/drillsense";

interface ExperimentsViewProps {
  data: AnalyzeResponse;
  experiments: ExperimentsResponse | null;
  t: (key: string) => string;
}

function DataTableCard({
  title,
  caption,
  icon,
  rows,
}: {
  title: string;
  caption?: string;
  icon?: React.ReactNode;
  rows: Record<string, unknown>[];
}) {
  if (!rows || rows.length === 0) return null;
  const cols = Object.keys(rows[0]);

  return (
    <div
      className="ds-theme-transition rounded-2xl border p-4 sm:p-5 space-y-3"
      style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
    >
      <div>
        <h3 className="flex items-center gap-2 text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
          {icon}
          <span>{title}</span>
        </h3>
        {caption && (
          <p className="mt-0.5 text-xs" style={{ color: "var(--ds-text-muted)" }}>
            {caption}
          </p>
        )}
      </div>

      <div className="overflow-x-auto rounded-xl border" style={{ borderColor: "var(--ds-border)" }}>
        <table className="w-full text-left text-xs">
          <thead>
            <tr
              className="border-b"
              style={{
                backgroundColor: "var(--ds-surface-2)",
                borderColor: "var(--ds-border)",
                color: "var(--ds-text-muted)",
              }}
            >
              {cols.map((c) => (
                <th key={c} className="py-2.5 px-3 font-semibold whitespace-nowrap">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rIdx) => (
              <tr key={rIdx} className="border-b last:border-none" style={{ borderColor: "var(--ds-border)" }}>
                {cols.map((c) => {
                  const val = row[c];
                  const formatted =
                    val === null || val === undefined
                      ? "—"
                      : typeof val === "boolean"
                        ? String(val)
                        : typeof val === "number"
                          ? Number.isInteger(val)
                            ? val.toLocaleString("en-US")
                            : val.toFixed(4).replace(/\.?0+$/, "")
                          : String(val);
                  return (
                    <td key={c} className="py-2 px-3 whitespace-nowrap font-mono" style={{ color: "var(--ds-text)" }}>
                      {formatted}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ExperimentsView({ data, experiments, t }: ExperimentsViewProps) {
  const fullComp =
    experiments?.week2_experiment_comparison ?? experiments?.experiment_comparison ?? [];
  const preTdComp =
    experiments?.week2_pre_td_active_drilling_comparison ?? experiments?.pre_td_comparison ?? [];
  const robComp =
    experiments?.week2_synthetic_robustness ?? experiments?.synthetic_robustness ?? [];

  const a = data.audit;
  const auditMeta = `${a.n_rows.toLocaleString("en-US")} × ${a.n_cols}  |  RAM: ${a.memory_mb.toFixed(2)} MB  |  UTC: ${String(
    a.is_monotonic_time
  )}  |  Dup: ${a.duplicate_timestamps}  |  dt: ${a.median_dt_sec ?? "—"} s  |  Gaps (> 60 s): ${a.gaps_over_60s}`;

  const detectedCols = (data.ingestion?.detected_columns ?? []).map((c) => ({
    raw_column: c.raw_column,
    matched_field: c.matched_field,
    target_si: c.target_si,
    source_unit: c.source_unit,
  }));

  return (
    <div className="space-y-5">
      <h2 className="flex items-center gap-2 text-lg font-bold" style={{ color: "var(--ds-text)" }}>
        <FlaskConical className="h-5 w-5" style={{ color: "var(--ds-accent)" }} />
        <span>{t("exp_hdr")}</span>
      </h2>

      {/* 1. Live Dataset Quality Audit FIRST */}
      <DataTableCard
        title={t("audit_hdr")}
        caption={auditMeta}
        icon={<ShieldCheck className="h-4 w-4 text-emerald-400" />}
        rows={a.column_summary ?? []}
      />

      {/* 2. Detected Channel & Unit Mapping Table */}
      <DataTableCard
        title={t("mapping_hdr")}
        caption={
          data.ingestion?.file_format
            ? `${data.ingestion.file_format.toUpperCase()} · ${detectedCols.length} mapped`
            : undefined
        }
        icon={<GitMerge className="h-4 w-4" style={{ color: "var(--ds-accent)" }} />}
        rows={detectedCols}
      />

      {/* 3. Historical Utah FORGE Benchmarks inside collapsed <details> */}
      {(fullComp.length > 0 || preTdComp.length > 0 || robComp.length > 0) && (
        <details
          className="ds-theme-transition group rounded-2xl border p-4 sm:p-5"
          style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
        >
          <summary
            className="flex cursor-pointer list-none items-center justify-between gap-2 text-sm font-bold select-none"
            style={{ color: "var(--ds-text)" }}
          >
            <span className="flex items-center gap-2">
              <Microscope className="h-4 w-4" style={{ color: "var(--ds-peach)" }} />
              <span>{t("hist_bench_toggle")}</span>
            </span>
            <ChevronDown
              className="h-4 w-4 transition-transform duration-200 group-open:rotate-180"
              style={{ color: "var(--ds-text-muted)" }}
            />
          </summary>

          <div className="mt-4 space-y-4">
            <DataTableCard title={t("exp_full_hdr")} caption={t("exp_full_cap")} rows={fullComp} />
            <DataTableCard title={t("exp_pre_hdr")} caption={t("exp_pre_cap")} rows={preTdComp} />
            <DataTableCard
              title={t("exp_rob_hdr")}
              icon={<Microscope className="h-4 w-4" style={{ color: "var(--ds-peach)" }} />}
              rows={robComp}
            />
          </div>
        </details>
      )}
    </div>
  );
}
