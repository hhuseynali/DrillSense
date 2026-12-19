"use client";

import React, { useMemo, useState } from "react";
import { Activity, AlertCircle, CheckCircle2, Download, FileCode2, FileWarning, Printer, Search, Wrench, X } from "lucide-react";
import { SemanticBadge } from "@/components/SemanticBadge";
import { triggerCsvDownload } from "@/lib/api";
import { formatTemplate } from "@/lib/format";
import { downloadHtmlReport, printPdfReport } from "@/lib/reportExport";
import type { AnalyzeResponse, LanguageCode } from "@/types/drillsense";

interface AlertsViewProps {
  data: AnalyzeResponse;
  lang: LanguageCode;
  stateLabels: Record<string, string>;
  searchQuery?: string;
  onSearchChange?: (q: string) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
}

function buildFallbackEventsCsv(events: AnalyzeResponse["explained_events"]): string {
  if (!events || events.length === 0) return "";
  const headers = Object.keys(events[0]);
  const escape = (val: unknown) => {
    const s = String(val ?? "");
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = [headers.join(",")];
  for (const row of events) {
    lines.push(headers.map((h) => escape(row[h])).join(","));
  }
  return lines.join("\n");
}

export function AlertsView({ data, lang, stateLabels, searchQuery = "", onSearchChange, t }: AlertsViewProps) {
  const events = data.explained_events ?? [];
  const availStates = useMemo(
    () => Array.from(new Set(events.map((e) => String(e.operational_state)))).sort(),
    [events]
  );
  const [selectedStates, setSelectedStates] = useState<string[] | null>(null);

  const activeStates = selectedStates ?? availStates;
  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return events.filter((e) => {
      if (!activeStates.includes(String(e.operational_state))) return false;
      if (!q) return true;
      return (
        String(e.event_id ?? "").toLowerCase().includes(q) ||
        String(e.operational_state ?? "").toLowerCase().includes(q) ||
        String(e.evidence ?? "").toLowerCase().includes(q) ||
        String(e.interpretation ?? "").toLowerCase().includes(q)
      );
    });
  }, [events, activeStates, searchQuery]);

  const toggleState = (st: string) => {
    const current = selectedStates ?? availStates;
    if (current.includes(st)) {
      const next = current.filter((x) => x !== st);
      setSelectedStates(next.length === 0 ? availStates : next);
    } else {
      setSelectedStates([...current, st]);
    }
  };

  const flaggedCount = Number(data.metrics?.n_alerts ?? 0);
  const safeStem =
    (data.well_name || "drillsense")
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, "_")
      .replace(/^_+|_+$/g, "")
      .slice(0, 48) || "drillsense";

  const handleDownloadFlagged = () => {
    const csv = data.flagged_rows_csv ?? "";
    if (csv) {
      triggerCsvDownload(csv, `drillsense_${safeStem}_${data.model_key}_${lang}_flagged_rows.csv`);
    }
  };

  const handleDownloadEvents = () => {
    const csv = buildFallbackEventsCsv(filtered);
    if (csv) {
      triggerCsvDownload(csv, `drillsense_${safeStem}_${data.model_key}_${lang}_explained_events.csv`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h2 className="flex items-center gap-2 text-lg font-bold" style={{ color: "var(--ds-text)" }}>
          <CheckCircle2 className="h-5 w-5" style={{ color: "var(--ds-accent)" }} />
          <span>{t("alerts_hdr")}</span>
        </h2>
        {filtered.length !== events.length && (
          <span
            className="rounded-full border px-3 py-1 text-xs font-semibold font-mono"
            style={{
              backgroundColor: "var(--ds-accent-soft)",
              borderColor: "var(--ds-border-strong)",
              color: "var(--ds-accent)",
            }}
          >
            {formatTemplate(t("filtered_badge"), { shown: filtered.length, total: events.length })}
          </span>
        )}
      </div>

      {/* Compact Mobile Search Input */}
      {onSearchChange && (
        <div
          className="ds-theme-transition flex sm:hidden items-center gap-2 rounded-xl border px-3 py-2"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border)",
          }}
        >
          <Search className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--ds-text-muted)" }} />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder={t("search_placeholder")}
            className="w-full bg-transparent text-xs outline-none"
            style={{ color: "var(--ds-text)" }}
          />
          {searchQuery.length > 0 && (
            <button
              type="button"
              onClick={() => onSearchChange("")}
              className="rounded p-0.5 cursor-pointer"
              style={{ color: "var(--ds-text-muted)" }}
              aria-label="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      )}

      {/* 4-Button Export Toolbar */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        <button
          type="button"
          onClick={handleDownloadFlagged}
          disabled={!data.flagged_rows_csv}
          className="ds-theme-transition flex items-center justify-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-semibold hover:-translate-y-0.5 disabled:opacity-50 cursor-pointer"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border-strong)",
            color: "var(--ds-text)",
          }}
        >
          <Download className="h-4 w-4 shrink-0" style={{ color: "var(--ds-accent)" }} />
          <span className="truncate">{formatTemplate(t("dl_rows"), { n: flaggedCount.toLocaleString("en-US") })}</span>
        </button>

        <button
          type="button"
          onClick={handleDownloadEvents}
          disabled={filtered.length === 0}
          className="ds-theme-transition flex items-center justify-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-semibold hover:-translate-y-0.5 disabled:opacity-50 cursor-pointer"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border-strong)",
            color: "var(--ds-text)",
          }}
        >
          <Download className="h-4 w-4 shrink-0" style={{ color: "var(--ds-peach)" }} />
          <span className="truncate">{formatTemplate(t("dl_events"), { n: filtered.length.toLocaleString("en-US") })}</span>
        </button>

        <button
          type="button"
          onClick={() => downloadHtmlReport(data, stateLabels, filtered, lang, t)}
          className="ds-theme-transition flex items-center justify-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-semibold hover:-translate-y-0.5 cursor-pointer"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border-strong)",
            color: "var(--ds-text)",
          }}
        >
          <FileCode2 className="h-4 w-4 shrink-0" style={{ color: "var(--ds-accent)" }} />
          <span className="truncate">{t("dl_report_html")}</span>
        </button>

        <button
          type="button"
          onClick={() => printPdfReport(data, stateLabels, filtered, lang, t)}
          className="ds-theme-transition flex items-center justify-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-semibold hover:-translate-y-0.5 cursor-pointer"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border-strong)",
            color: "var(--ds-text)",
          }}
        >
          <Printer className="h-4 w-4 shrink-0" style={{ color: "var(--ds-peach)" }} />
          <span className="truncate">{t("dl_report_pdf")}</span>
        </button>
      </div>

      {events.length === 0 ? (
        <div
          className="rounded-2xl border p-6 text-center"
          style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
        >
          <p className="text-sm font-semibold" style={{ color: "var(--ds-text)" }}>
            {t("no_events_title")}
          </p>
          <p className="mt-1 text-xs" style={{ color: "var(--ds-text-muted)" }}>
            {t("no_events")}
          </p>
        </div>
      ) : (
        <>
          {/* Operational State Filter Pills */}
          <div className="space-y-2">
            <p className="text-xs font-bold uppercase tracking-wider" style={{ color: "var(--ds-text-muted)" }}>
              {t("filter_states")}
            </p>
            <div className="flex flex-wrap gap-2">
              {availStates.map((st) => {
                const active = activeStates.includes(st);
                const lbl = stateLabels[st] ?? st;
                return (
                  <button
                    key={st}
                    type="button"
                    onClick={() => toggleState(st)}
                    className="ds-theme-transition rounded-full border px-3.5 py-1.5 text-xs font-semibold cursor-pointer"
                    style={{
                      backgroundColor: active ? "var(--ds-accent)" : "var(--ds-surface)",
                      borderColor: active ? "var(--ds-accent)" : "var(--ds-border)",
                      color: active ? "var(--ds-accent-text)" : "var(--ds-text-muted)",
                    }}
                  >
                    {lbl}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Events Table */}
          <div
            className="ds-theme-transition rounded-2xl border overflow-hidden"
            style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
          >
            <div className="overflow-x-auto">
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
                    <th className="py-3 px-4 font-semibold">{t("col_evt_id")}</th>
                    <th className="py-3 px-4 font-semibold">{t("col_state")}</th>
                    <th className="py-3 px-4 font-semibold text-right">{t("col_count")}</th>
                    <th className="py-3 px-4 font-semibold text-right">{t("col_dur_s")}</th>
                    <th className="py-3 px-4 font-semibold text-right">{t("col_peak")}</th>
                    <th className="py-3 px-4 font-semibold">{t("col_evid")}</th>
                    <th className="py-3 px-4 font-semibold">{t("col_interp")}</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((evt) => (
                    <tr key={String(evt.event_id)} className="border-b last:border-none" style={{ borderColor: "var(--ds-border)" }}>
                      <td className="py-2.5 px-4 font-mono font-semibold" style={{ color: "var(--ds-text)" }}>
                        {evt.event_id}
                      </td>
                      <td className="py-2.5 px-4">{stateLabels[String(evt.operational_state)] ?? evt.operational_state}</td>
                      <td className="py-2.5 px-4 text-right font-mono">{Number(evt.n_samples).toLocaleString("en-US")}</td>
                      <td className="py-2.5 px-4 text-right font-mono">{Number(evt.duration_sec).toFixed(0)} s</td>
                      <td className="py-2.5 px-4 text-right font-mono">{Number(evt.peak_score).toFixed(4)}</td>
                      <td className="py-2.5 px-4 max-w-xs">{evt.evidence}</td>
                      <td className="py-2.5 px-4 max-w-xs">{evt.interpretation}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Top-5 Engineering Explanation Cards */}
          <div className="space-y-4">
            <h3 className="flex items-center gap-2 text-base font-bold" style={{ color: "var(--ds-text)" }}>
              <FileWarning className="h-4 w-4 text-amber-400" />
              <span>{t("cards_hdr")}</span>
            </h3>

            <div className="grid grid-cols-1 gap-4">
              {filtered.slice(0, 5).map((evt) => {
                const stLbl = stateLabels[String(evt.operational_state)] ?? String(evt.operational_state);
                const peakStr = Number(evt.peak_score).toFixed(4);
                return (
                  <div
                    key={String(evt.event_id)}
                    className="ds-theme-transition rounded-2xl border p-4 sm:p-5 space-y-3"
                    style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h4 className="text-sm sm:text-base font-bold" style={{ color: "var(--ds-text)" }}>
                        {evt.event_id} — {evt.time_window}
                      </h4>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <SemanticBadge tone="red" icon={<AlertCircle className="h-3.5 w-3.5" />}>
                        {t("badge_review")}
                      </SemanticBadge>
                      <SemanticBadge tone="blue" icon={<Wrench className="h-3.5 w-3.5" />}>
                        {stLbl}
                      </SemanticBadge>
                      <SemanticBadge tone="orange" icon={<Activity className="h-3.5 w-3.5" />}>
                        {formatTemplate(t("badge_peak"), { score: peakStr })}
                      </SemanticBadge>
                    </div>

                    <div className="space-y-1.5 text-xs sm:text-sm leading-relaxed">
                      <p>
                        <strong style={{ color: "var(--ds-text)" }}>{t("lbl_evidence")}: </strong>
                        <span style={{ color: "var(--ds-text-muted)" }}>{evt.evidence}</span>
                      </p>
                      <p>
                        <strong style={{ color: "var(--ds-text)" }}>{t("lbl_interp")}: </strong>
                        <span style={{ color: "var(--ds-text-muted)" }}>{evt.interpretation}</span>
                      </p>
                      <p>
                        <strong style={{ color: "var(--ds-text)" }}>{t("lbl_context")}: </strong>
                        <span style={{ color: "var(--ds-text-muted)" }}>{evt.inspection_context}</span>
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
