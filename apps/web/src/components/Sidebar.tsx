"use client";

import React, { useRef, useState } from "react";
import { Database, FileSpreadsheet, SlidersHorizontal, UploadCloud, X } from "lucide-react";
import { DrillSenseCompactIcon, DrillSenseLogo } from "@/components/BrandAssets";
import { BIT_SIZE_PRESETS, MODEL_KEYS, WELL_PROFILES } from "@/lib/constants";
import { formatTemplate } from "@/lib/format";
import type { EvalPartition, ModelKey, NavView, ThemeMode, WellProfileKey } from "@/types/drillsense";

export interface SidebarNavItem {
  key: NavView;
  label: string;
  icon: React.ReactNode;
}

interface SidebarProps {
  theme: ThemeMode;
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  navItems: SidebarNavItem[];
  activeNav: NavView;
  onChangeNav: (view: NavView) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
  modelLabels: Record<string, string>;
  wellName: string;
  isCustomCsv: boolean;
  uploadedFileName: string | null;
  fileFormat?: string | null;
  medianDtSec: number | null;
  nRows: number;
  profileKey: WellProfileKey;
  onChangeProfileKey: (key: WellProfileKey) => void;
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
    navItems,
    activeNav,
    onChangeNav,
    t,
    modelLabels,
    wellName,
    isCustomCsv,
    uploadedFileName,
    fileFormat,
    medianDtSec,
    nRows,
    profileKey,
    onChangeProfileKey,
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
    const lower = f.name.toLowerCase();
    if (
      lower.endsWith(".csv") ||
      lower.endsWith(".xlsx") ||
      lower.endsWith(".las") ||
      f.type.includes("csv") ||
      f.type.includes("spreadsheetml")
    ) {
      onUploadCsv(f);
    }
  };

  const sidebarBody = (isCollapsed: boolean) => (
    <div className="flex h-full flex-col justify-between overflow-y-auto px-3.5 py-5">
      <div className="space-y-6">
        {/* Brand Logo (UI Fry clean minimal flame + wordmark) */}
        <div className="flex items-center justify-between gap-2 px-1">
          {isCollapsed ? (
            <div className="mx-auto">
              <DrillSenseCompactIcon theme={theme} />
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

        {/* Navigation Links (UI Fry vertical nav with tonal active row + lime accent) */}
        <nav aria-label="Main navigation" className="space-y-1">
          {navItems.map((item) => {
            const active = activeNav === item.key;
            return (
              <button
                key={item.key}
                type="button"
                title={item.label}
                onClick={() => {
                  onChangeNav(item.key);
                  onCloseMobile();
                }}
                className={`ds-theme-transition flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-[13px] font-medium cursor-pointer ${
                  isCollapsed ? "justify-center" : "text-left"
                }`}
                style={{
                  backgroundColor: active ? "var(--ds-surface-2)" : "transparent",
                  color: active ? "var(--ds-accent)" : "var(--ds-text-muted)",
                }}
              >
                <span className="shrink-0">{item.icon}</span>
                {!isCollapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>

        {!isCollapsed && (
          <>
            {/* Data Source */}
            <section className="space-y-3 pt-1 border-t" style={{ borderColor: "var(--ds-border)" }}>
              <div
                className="flex items-center gap-2 pt-3 text-[11px] font-bold uppercase tracking-wider"
                style={{ color: "var(--ds-text-subtle)" }}
              >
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
                className="ds-theme-transition rounded-xl border border-dashed p-3 text-center cursor-pointer hover:opacity-95"
                style={{
                  borderColor: dragActive ? "var(--ds-accent)" : "var(--ds-border-strong)",
                  backgroundColor: dragActive ? "var(--ds-accent-soft)" : "var(--ds-surface-2)",
                }}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".csv,.xlsx,.las,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                  className="hidden"
                  onChange={(e) => handleFiles(e.target.files)}
                />
                <UploadCloud className="mx-auto h-4 w-4 mb-1" style={{ color: "var(--ds-accent)" }} />
                <p className="text-xs font-semibold" style={{ color: "var(--ds-text)" }}>
                  {t("sb_upload")}
                </p>
                <p className="mt-0.5 text-[10.5px] leading-snug" style={{ color: "var(--ds-text-muted)" }}>
                  {t("sb_upload_help")}
                </p>
              </div>

              {uploadedFileName && (
                <div
                  className="flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs"
                  style={{
                    backgroundColor: "var(--ds-accent-soft)",
                    borderColor: "var(--ds-border-strong)",
                    color: "var(--ds-text)",
                  }}
                >
                  <span className="flex items-center gap-1.5 truncate font-medium">
                    <FileSpreadsheet className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--ds-accent)" }} />
                    <span className="truncate">{uploadedFileName}</span>
                    {fileFormat && (
                      <span
                        className="rounded px-1.5 py-0.5 text-[9.5px] font-bold uppercase shrink-0"
                        style={{
                          backgroundColor: "var(--ds-surface)",
                          color: "var(--ds-accent)",
                        }}
                      >
                        {fileFormat.toUpperCase()}
                      </span>
                    )}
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

              {/* Bit diameter + standard presets */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <label className="block text-[11px] font-medium" style={{ color: "var(--ds-text-muted)" }}>
                    {t("sb_bit_presets")}
                  </label>
                  <span className="font-mono text-[11px] font-semibold" style={{ color: "var(--ds-accent)" }}>
                    {(bitDiamIn * 25.4).toFixed(1)} mm
                  </span>
                </div>
                <div className="flex flex-wrap gap-1">
                  {BIT_SIZE_PRESETS.map((preset) => {
                    const active = Math.abs(bitDiamIn - preset.inches) < 0.01;
                    return (
                      <button
                        key={preset.inches}
                        type="button"
                        disabled={isLoading}
                        onClick={() => onChangeBitDiamIn(preset.inches)}
                        title={`${preset.inches}" (${preset.mm} mm)`}
                        className="ds-theme-transition rounded-lg border px-2 py-1 text-[10.5px] font-mono font-semibold cursor-pointer"
                        style={{
                          backgroundColor: active ? "var(--ds-accent)" : "var(--ds-surface-2)",
                          borderColor: active ? "var(--ds-accent)" : "var(--ds-border)",
                          color: active ? "var(--ds-accent-text)" : "var(--ds-text-muted)",
                        }}
                      >
                        {preset.inches}&quot;
                      </button>
                    );
                  })}
                </div>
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
                  className="ds-theme-transition w-full rounded-xl border px-3 py-1.5 text-xs font-mono font-medium focus:outline-none"
                  style={{
                    backgroundColor: "var(--ds-surface-2)",
                    borderColor: "var(--ds-border)",
                    color: "var(--ds-text)",
                  }}
                />
              </div>
            </section>

            {/* Model & Calibration */}
            <section className="space-y-3 pt-1 border-t" style={{ borderColor: "var(--ds-border)" }}>
              <div
                className="flex items-center gap-2 pt-3 text-[11px] font-bold uppercase tracking-wider"
                style={{ color: "var(--ds-text-subtle)" }}
              >
                <SlidersHorizontal className="h-3.5 w-3.5" style={{ color: "var(--ds-peach)" }} />
                <span>{t("sb_model_hdr")}</span>
              </div>

              {/* Well Profile selector */}
              <div className="space-y-1">
                <label className="block text-[11px] font-medium" style={{ color: "var(--ds-text-muted)" }}>
                  {t("sb_profile_lbl")}
                </label>
                <select
                  value={profileKey}
                  disabled={isLoading}
                  onChange={(e) => onChangeProfileKey(e.target.value as WellProfileKey)}
                  className="ds-theme-transition w-full rounded-xl border px-2.5 py-2 text-xs font-medium focus:outline-none cursor-pointer"
                  style={{
                    backgroundColor: "var(--ds-surface-2)",
                    borderColor: "var(--ds-border)",
                    color: "var(--ds-text)",
                  }}
                >
                  {WELL_PROFILES.map((p) => (
                    <option key={p.key} value={p.key}>
                      {t(p.labelKey)}
                    </option>
                  ))}
                </select>
              </div>

              {/* Model selector */}
              <div className="space-y-1">
                <label className="block text-[11px] font-medium" style={{ color: "var(--ds-text-muted)" }}>
                  {t("sb_model_lbl")}
                </label>
                <select
                  value={modelKey}
                  disabled={isLoading}
                  onChange={(e) => onChangeModelKey(e.target.value as ModelKey)}
                  className="ds-theme-transition w-full rounded-xl border px-2.5 py-2 text-xs font-medium focus:outline-none cursor-pointer"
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
                <label className="block text-[11px] font-medium" style={{ color: "var(--ds-text-muted)" }}>
                  {t("sb_eval_win")}
                </label>
                <div
                  className="grid grid-cols-2 gap-1 rounded-xl border p-1"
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
                        className="ds-theme-transition rounded-lg px-2 py-1.5 text-[11px] font-semibold cursor-pointer"
                        style={{
                          backgroundColor: active ? "var(--ds-accent)" : "transparent",
                          color: active ? "var(--ds-accent-text)" : "var(--ds-text-muted)",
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
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium" style={{ color: "var(--ds-text-muted)" }}>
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
                  className="w-full cursor-pointer"
                  style={{ accentColor: "var(--ds-accent)" }}
                />
              </div>

              {/* Persistence filter slider */}
              <div className="space-y-1">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium" style={{ color: "var(--ds-text-muted)" }}>
                    {t("sb_persist")}
                  </span>
                  <span className="font-mono font-semibold" style={{ color: "var(--ds-peach)" }}>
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
                  className="w-full cursor-pointer"
                  style={{ accentColor: "var(--ds-peach)" }}
                />
              </div>
            </section>
          </>
        )}
      </div>

      {/* Bottom UI Fry Promo-style Well Metadata Card */}
      {!isCollapsed && (
        <div
          className="ds-promo-pattern ds-theme-transition mt-6 rounded-2xl border p-3.5 space-y-2.5"
          style={{
            backgroundColor: "var(--ds-surface-2)",
            borderColor: "var(--ds-border)",
          }}
        >
          <p className="text-xs font-bold truncate" style={{ color: "var(--ds-text)" }}>
            {(isCustomCsv
              ? formatTemplate(t("sb_well_meta_custom_1"), { name: wellName })
              : t("sb_well_meta_1")
            ).replace(/\*\*/g, "")}
          </p>
          <p className="text-[11px] leading-snug" style={{ color: "var(--ds-text-muted)" }}>
            {(isCustomCsv
              ? formatTemplate(t("sb_well_meta_custom_2"), {
                  dt: dtDisplay,
                  rows: nRows.toLocaleString("en-US"),
                })
              : t("sb_well_meta_2")
            ).replace(/\*\*/g, "")}
          </p>
          <div
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-full py-1.5 text-[11px] font-bold"
            style={{
              backgroundColor: "var(--ds-accent)",
              color: "var(--ds-accent-text)",
            }}
          >
            <span
              className="ds-live-dot h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: "var(--ds-accent-text)" }}
            />
            <span>
              {isCustomCsv
                ? `${(fileFormat ?? "CSV").toUpperCase()} • Active`
                : "SI / UTC • Live"}
            </span>
          </div>
        </div>
      )}
    </div>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <aside
        className={`ds-theme-transition hidden lg:block shrink-0 border-r ${
          collapsed ? "w-[74px]" : "w-[276px]"
        }`}
        style={{
          backgroundColor: "var(--ds-sidebar)",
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
            className="relative z-10 w-[280px] max-w-[85vw] h-full border-r shadow-2xl"
            style={{
              backgroundColor: "var(--ds-sidebar)",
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
