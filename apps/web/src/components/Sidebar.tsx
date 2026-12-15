"use client";

import React, { useRef, useState } from "react";
import { Database, FileSpreadsheet, SlidersHorizontal, UploadCloud, X } from "lucide-react";
import { DrillSenseCompactIcon, DrillSenseLogo } from "@/components/BrandAssets";
import { MODEL_KEYS } from "@/lib/constants";
import { formatTemplate } from "@/lib/format";
import type { EvalPartition, ModelKey, ThemeMode } from "@/types/drillsense";

interface SidebarProps {
  theme: ThemeMode;
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
  modelLabels: Record<string, string>;
  wellName: string;
  isCustomCsv: boolean;
  uploadedFileName: string | null;
  medianDtSec: number | null;
  nRows: number;
  bitDiamIn: number;
  onChangeBitDiamIn: (val: number) => void;
  onUploadCsv: (file: File) => void;
  onClearCsv: () => void;
  modelKey: ModelKey;
  onChangeModelKey: (key: ModelKey) => void;
  evalPartition: EvalPartition;
  onChangeEvalPartition: (val: EvalPartition) => void;
  valAlertRate: number;
  onChangeValAlertRate: (val: number) => void;
  minConsecutive: number;
  onChangeMinConsecutive: (val: number) => void;
  isLoading: boolean;
}

export function Sidebar(props: SidebarProps) {
  const {
    theme,
    collapsed,
    mobileOpen,
    onCloseMobile,
    t,
    modelLabels,
    wellName,
    isCustomCsv,
    uploadedFileName,
    medianDtSec,
    nRows,
    bitDiamIn,
    onChangeBitDiamIn,
    onUploadCsv,
    onClearCsv,
    modelKey,
    onChangeModelKey,
    evalPartition,
    onChangeEvalPartition,
    valAlertRate,
    onChangeValAlertRate,
    minConsecutive,
    onChangeMinConsecutive,
    isLoading,
  } = props;

  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const dtDisplay = medianDtSec !== null && Number.isFinite(medianDtSec) ? String(medianDtSec) : "—";

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const f = files[0];
    if (f.name.toLowerCase().endsWith(".csv") || f.type.includes("csv")) {
      onUploadCsv(f);
    }
  };

  const sidebarBody = (isCollapsed: boolean) => (
    <div className="flex h-full flex-col justify-between overflow-y-auto px-4 py-4">
      <div className="space-y-5">
        {/* Logo */}
        <div className="flex items-center justify-between gap-2">
          {isCollapsed ? (
            <div className="mx-auto">
              <DrillSenseCompactIcon />
            </div>
          ) : (
            <DrillSenseLogo theme={theme} />
          )}
          {mobileOpen && (
            <button
              type="button"
              onClick={onCloseMobile}
              className="lg:hidden rounded-lg p-1.5 hover:opacity-80 cursor-pointer"
              style={{ color: "var(--ds-text-muted)" }}
              aria-label="Close sidebar"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {!isCollapsed && (
          <>
            {/* Dynamic Well Metadata Card */}
            <div
              className="ds-theme-transition rounded-xl border p-3.5 space-y-1.5"
              style={{
                backgroundColor: "var(--ds-surface-2)",
                borderColor: "var(--ds-border)",
              }}
            >
              <div className="flex items-center gap-2 text-xs font-semibold" style={{ color: "var(--ds-text)" }}>
                <span className="h-2 w-2 rounded-full bg-teal-500 shrink-0" />
                <span className="truncate">
                  {isCustomCsv
                    ? formatTemplate(t("sb_well_meta_custom_1"), { name: wellName })
                    : t("sb_well_meta_1").replace(/\*\*/g, "")}
                </span>
              </div>
              <p className="text-xs leading-relaxed" style={{ color: "var(--ds-text-muted)" }}>
                {isCustomCsv
                  ? formatTemplate(t("sb_well_meta_custom_2"), {
                      dt: dtDisplay,
                      rows: nRows.toLocaleString(),
                    })
                  : t("sb_well_meta_2").replace(/\*\*/g, "")}
              </p>
            </div>

            {/* Data Source */}
            <section className="space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider" style={{ color: "var(--ds-text-muted)" }}>
                <Database className="h-3.5 w-3.5" style={{ color: "var(--ds-accent)" }} />
                <span>{t("sb_data_hdr")}</span>
              </div>

              {/* Drag-and-drop CSV Uploader */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragActive(false);
                  handleFiles(e.dataTransfer.files);
                }}
                onClick={() => fileInputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click();
                }}
                className="ds-theme-transition rounded-xl border-2 border-dashed p-3.5 text-center cursor-pointer hover:opacity-95"
                style={{
                  borderColor: dragActive ? "var(--ds-accent)" : "var(--ds-border-strong)",
                  backgroundColor: dragActive ? "rgba(20, 184, 166, 0.08)" : "var(--ds-surface-2)",
                }}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv,text/csv"
                  className="hidden"
                  onChange={(e) => handleFiles(e.target.files)}
                />
                <UploadCloud className="mx-auto h-5 w-5 mb-1.5" style={{ color: "var(--ds-accent)" }} />
                <p className="text-xs font-semibold" style={{ color: "var(--ds-text)" }}>
                  {t("sb_upload")}
                </p>
                <p className="mt-1 text-[11px] leading-snug" style={{ color: "var(--ds-text-muted)" }}>
                  {t("sb_upload_help")}
                </p>
              </div>

              {uploadedFileName && (
                <div
                  className="flex items-center justify-between gap-2 rounded-lg border px-2.5 py-2 text-xs"
                  style={{
                    backgroundColor: "rgba(20, 184, 166, 0.1)",
                    borderColor: "rgba(20, 184, 166, 0.35)",
                    color: "var(--ds-text)",
                  }}
                >
                  <span className="flex items-center gap-1.5 truncate font-medium">
                    <FileSpreadsheet className="h-3.5 w-3.5 shrink-0 text-teal-400" />
                    <span className="truncate">{uploadedFileName}</span>
                  </span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      if (fileInputRef.current) fileInputRef.current.value = "";
                      onClearCsv();
                    }}
                    className="rounded p-0.5 hover:bg-black/10 dark:hover:bg-white/10 cursor-pointer"
                    title="Reset to Utah FORGE default"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}

              {/* Bit diameter */}
              <div className="space-y-1">
                <label className="block text-xs font-medium" style={{ color: "var(--ds-text)" }}>
                  {t("sb_bit_diam")}
                </label>
                <input
                  type="number"
                  min={3}
                  max={36}
                  step={0.25}
                  value={bitDiamIn}
                  disabled={isLoading}
                  onChange={(e) => {
                    const v = parseFloat(e.target.value);
                    if (Number.isFinite(v) && v >= 3 && v <= 36) onChangeBitDiamIn(v);
                  }}
                  className="ds-theme-transition w-full rounded-lg border px-3 py-1.5 text-xs font-medium focus:outline-none"
                  style={{
                    backgroundColor: "var(--ds-surface-2)",
                    borderColor: "var(--ds-border)",
                    color: "var(--ds-text)",
                  }}
                />
                <p className="text-[11px]" style={{ color: "var(--ds-text-subtle)" }}>
                  {t("sb_bit_help")}
                </p>
              </div>
            </section>

            {/* Model & Calibration */}
            <section className="space-y-3 pt-1">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider" style={{ color: "var(--ds-text-muted)" }}>
                <SlidersHorizontal className="h-3.5 w-3.5" style={{ color: "var(--ds-accent-2)" }} />
                <span>{t("sb_model_hdr")}</span>
              </div>

              {/* Model selector */}
              <div className="space-y-1">
                <label className="block text-xs font-medium" style={{ color: "var(--ds-text)" }}>
                  {t("sb_model_lbl")}
                </label>
                <select
                  value={modelKey}
                  disabled={isLoading}
                  onChange={(e) => onChangeModelKey(e.target.value as ModelKey)}
                  className="ds-theme-transition w-full rounded-lg border px-2.5 py-2 text-xs font-medium focus:outline-none cursor-pointer"
                  style={{
                    backgroundColor: "var(--ds-surface-2)",
                    borderColor: "var(--ds-border)",
                    color: "var(--ds-text)",
                  }}
                >
                  {MODEL_KEYS.map((k) => (
                    <option key={k} value={k}>
                      {modelLabels[k] ?? k.toUpperCase()}
                    </option>
                  ))}
                </select>
              </div>

              {/* Eval Window toggle */}
              <div className="space-y-1.5">
                <label className="block text-xs font-medium" style={{ color: "var(--ds-text)" }}>
                  {t("sb_eval_win")}
                </label>
                <div
                  className="grid grid-cols-2 gap-1 rounded-lg border p-1"
                  style={{
                    backgroundColor: "var(--ds-surface-2)",
                    borderColor: "var(--ds-border)",
                  }}
                >
                  {(["val_and_test", "test_only"] as EvalPartition[]).map((opt) => {
                    const active = evalPartition === opt;
                    return (
                      <button
                        key={opt}
                        type="button"
                        disabled={isLoading}
                        onClick={() => onChangeEvalPartition(opt)}
                        className="ds-theme-transition rounded-md px-2 py-1.5 text-[11px] font-semibold cursor-pointer"
                        style={{
                          backgroundColor: active ? "var(--ds-accent)" : "transparent",
                          color: active ? "#FFFFFF" : "var(--ds-text-muted)",
                        }}
                      >
                        {opt === "val_and_test" ? t("eval_vt") : t("eval_t")}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Validation Alert Rate slider */}
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium" style={{ color: "var(--ds-text)" }}>
                    {t("sb_val_rate")}
                  </span>
                  <span className="font-mono font-semibold" style={{ color: "var(--ds-accent)" }}>
                    {(valAlertRate * 100).toFixed(0)}%
                  </span>
                </div>
                <input
                  type="range"
                  min={0.01}
                  max={0.1}
                  step={0.01}
                  value={valAlertRate}
                  onChange={(e) => onChangeValAlertRate(parseFloat(e.target.value))}
                  className="w-full accent-teal-500 cursor-pointer"
                />
                <p className="text-[11px]" style={{ color: "var(--ds-text-subtle)" }}>
                  {t("sb_val_help")}
                </p>
              </div>

              {/* Persistence filter slider */}
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium" style={{ color: "var(--ds-text)" }}>
                    {t("sb_persist")}
                  </span>
                  <span className="font-mono font-semibold" style={{ color: "var(--ds-accent-2)" }}>
                    {minConsecutive}
                  </span>
                </div>
                <input
                  type="range"
                  min={1}
                  max={10}
                  step={1}
                  value={minConsecutive}
                  onChange={(e) => onChangeMinConsecutive(parseInt(e.target.value, 10))}
                  className="w-full accent-sky-500 cursor-pointer"
                />
                <p className="text-[11px]" style={{ color: "var(--ds-text-subtle)" }}>
                  {t("sb_persist_help")}
                </p>
              </div>
            </section>
          </>
        )}
      </div>

      {!isCollapsed && (
        <div className="pt-4 mt-4 border-t" style={{ borderColor: "var(--ds-border)" }}>
          <p className="text-[11px] leading-relaxed" style={{ color: "var(--ds-text-subtle)" }}>
            {t("sb_footer")}
          </p>
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        className={`ds-theme-transition hidden lg:block shrink-0 border-r ${
          collapsed ? "w-[74px]" : "w-[304px]"
        }`}
        style={{
          backgroundColor: "var(--ds-surface)",
          borderColor: "var(--ds-border)",
        }}
      >
        <div className="sticky top-0 h-screen">{sidebarBody(collapsed)}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/60 backdrop-blur-xs" onClick={onCloseMobile} />
          <aside
            className="relative z-10 w-[304px] max-w-[85vw] h-full border-r shadow-2xl"
            style={{
              backgroundColor: "var(--ds-surface)",
              borderColor: "var(--ds-border)",
            }}
          >
            {sidebarBody(false)}
          </aside>
        </div>
      )}
    </>
  );
}
