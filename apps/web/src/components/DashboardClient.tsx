"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, BellRing, FlaskConical, LayoutGrid, Loader2, PlayCircle } from "lucide-react";
import { AlertsView } from "@/components/AlertsView";
import { ExperimentsView } from "@/components/ExperimentsView";
import { HeroBanner } from "@/components/HeroBanner";
import { OverviewView } from "@/components/OverviewView";
import { ReplayView } from "@/components/ReplayView";
import { Sidebar } from "@/components/Sidebar";
import { TopBar } from "@/components/TopBar";
import { analyzeCsv, fetchAnalyze, fetchExperiments, fetchTranslations } from "@/lib/api";
import { FALLBACK_MODEL_LABELS, FALLBACK_STATE_LABELS, FALLBACK_UI, WELL_PROFILES } from "@/lib/constants";
import { telemetryToPoints } from "@/lib/format";
import type {
  AnalyzeResponse,
  EvalPartition,
  ExperimentsResponse,
  LanguageCode,
  ModelKey,
  NavView,
  ThemeMode,
  TranslationsResponse,
  WellProfileKey,
} from "@/types/drillsense";

export function DashboardClient() {
  const [lang, setLang] = useState<LanguageCode>("az");
  const [theme, setTheme] = useState<ThemeMode>("dark");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const [navView, setNavView] = useState<NavView>("overview");
  const [profileKey, setProfileKey] = useState<WellProfileKey>("standard");
  const [modelKey, setModelKey] = useState<ModelKey>("exp_c");
  const [evalPartition, setEvalPartition] = useState<EvalPartition>("val_and_test");
  const [valAlertRate, setValAlertRate] = useState<number>(0.05);
  const [minConsecutive, setMinConsecutive] = useState<number>(3);
  const [bitDiamIn, setBitDiamIn] = useState<number>(8.75);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);

  const [translations, setTranslations] = useState<TranslationsResponse | null>(null);
  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [experiments, setExperiments] = useState<ExperimentsResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Sync theme attribute on <html>
  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    if (theme === "dark") {
      document.documentElement.classList.add("dark");
    } else {
      document.documentElement.classList.remove("dark");
    }
  }, [theme]);

  // Sync lang attribute
  useEffect(() => {
    document.documentElement.setAttribute("lang", lang);
  }, [lang]);

  // Fetch translations when lang changes
  useEffect(() => {
    let active = true;
    fetchTranslations(lang)
      .then((res) => {
        if (active) setTranslations(res);
      })
      .catch(() => {
        // Fallback UI strings remain active if backend is temporarily unreachable
      });
    return () => {
      active = false;
    };
  }, [lang]);

  // Fetch Week 2 experiments once
  useEffect(() => {
    let active = true;
    fetchExperiments()
      .then((res) => {
        if (active) setExperiments(res);
      })
      .catch(() => {
        // Non-fatal
      });
    return () => {
      active = false;
    };
  }, []);

  const handleProfileChange = useCallback((nextKey: WellProfileKey) => {
    setProfileKey(nextKey);
    const prof = WELL_PROFILES.find((p) => p.key === nextKey);
    if (prof) {
      setBitDiamIn(prof.defaultBitIn);
      setValAlertRate(prof.defaultValRate);
      setMinConsecutive(prof.defaultMinCons);
    }
  }, []);

  // Run analysis whenever parameters or uploaded CSV change
  const runAnalysis = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {
        modelKey,
        valAlertRate,
        minConsecutive,
        evalPartition,
        lang,
        maxPoints: 1200,
        profileKey,
      };
      const result = uploadedFile
        ? await analyzeCsv(uploadedFile, bitDiamIn, params)
        : await fetchAnalyze(params);
      setAnalysis(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run DrillSense pipeline");
    } finally {
      setLoading(false);
    }
  }, [modelKey, valAlertRate, minConsecutive, evalPartition, lang, uploadedFile, bitDiamIn, profileKey]);

  useEffect(() => {
    const timer = setTimeout(() => {
      void runAnalysis();
    }, 180);
    return () => clearTimeout(timer);
  }, [runAnalysis]);

  const uiStrings = translations?.ui ?? FALLBACK_UI;
  const modelLabels = translations?.model_labels ?? FALLBACK_MODEL_LABELS;
  const stateLabels = translations?.state_labels ?? FALLBACK_STATE_LABELS;

  const t = useCallback(
    (key: string) => {
      return uiStrings[key] ?? FALLBACK_UI[key] ?? key;
    },
    [uiStrings]
  );

  const points = useMemo(() => telemetryToPoints(analysis?.telemetry), [analysis?.telemetry]);

  const navItems: { key: NavView; label: string; icon: React.ReactNode }[] = [
    { key: "overview", label: t("nav_overview"), icon: <LayoutGrid className="h-4 w-4" /> },
    { key: "replay", label: t("nav_replay"), icon: <PlayCircle className="h-4 w-4" /> },
    { key: "alerts", label: t("nav_alerts"), icon: <BellRing className="h-4 w-4" /> },
    { key: "experiments", label: t("nav_experiments"), icon: <FlaskConical className="h-4 w-4" /> },
  ];

  const sourceLabel = analysis ? t(analysis.source_key) : t("src_cloud");
  const wellName =
    analysis?.well_name ??
    (uploadedFile ? uploadedFile.name.replace(/\.(csv|xlsx|las)$/i, "") : "Utah FORGE 16B(78)-32");
  const activeModelLabel = modelLabels[modelKey] ?? analysis?.model_label ?? modelKey.toUpperCase();

  return (
    <div className="min-h-screen flex">
      <Sidebar
        theme={theme}
        collapsed={sidebarCollapsed}
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        navItems={navItems}
        activeNav={navView}
        onChangeNav={setNavView}
        t={t}
        modelLabels={modelLabels}
        wellName={wellName}
        isCustomCsv={Boolean(uploadedFile)}
        uploadedFileName={uploadedFile?.name ?? null}
        fileFormat={analysis?.ingestion?.file_format ?? null}
        medianDtSec={analysis?.audit?.median_dt_sec ?? 10}
        nRows={analysis?.audit?.n_rows ?? analysis?.metrics?.n_rows ?? 0}
        profileKey={profileKey}
        onChangeProfileKey={handleProfileChange}
        bitDiamIn={bitDiamIn}
        onChangeBitDiamIn={setBitDiamIn}
        onUploadCsv={(file) => setUploadedFile(file)}
        onClearCsv={() => setUploadedFile(null)}
        modelKey={modelKey}
        onChangeModelKey={setModelKey}
        evalPartition={evalPartition}
        onChangeEvalPartition={setEvalPartition}
        valAlertRate={valAlertRate}
        onChangeValAlertRate={setValAlertRate}
        minConsecutive={minConsecutive}
        onChangeMinConsecutive={setMinConsecutive}
        isLoading={loading}
      />

      <div className="flex-1 min-w-0 flex flex-col">
        <TopBar
          lang={lang}
          onChangeLang={setLang}
          theme={theme}
          onToggleTheme={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
          sidebarCollapsed={sidebarCollapsed}
          onToggleSidebar={() => setSidebarCollapsed((c) => !c)}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
          themeLabel={theme === "dark" ? t("theme_light") : t("theme_dark")}
          searchQuery={searchQuery}
          searchPlaceholder={t("search_placeholder")}
          onSearchChange={(q) => {
            setSearchQuery(q);
            if (q.trim().length > 0 && navView !== "alerts") {
              setNavView("alerts");
            }
          }}
        />

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1520px] w-full mx-auto space-y-6">
          <HeroBanner
            wellName={wellName}
            title={t("hero_title")}
            caption={t("hero_caption")}
            sourceLabel={sourceLabel}
            nRows={analysis?.audit?.n_rows ?? analysis?.metrics?.n_rows ?? 0}
            modelLabel={activeModelLabel}
            badgeSi={t("badge_si")}
            badgeProto={t("badge_proto")}
            summaryTitle={t("well_summary_title")}
            maxDepthLbl={t("max_depth_lbl")}
            maxDepthM={analysis?.max_depth_m ?? 0}
            medMseLbl={t("med_mse_lbl")}
            medMseSub={t("med_mse_sub")}
            drillMedianMseMpa={analysis?.drill_median_mse_mpa ?? null}
            calculatingText={t("calculating")}
          />

          {/* Compact Mobile Tab Bar (hidden on lg+ where nav lives in Sidebar) */}
          <nav
            aria-label="Mobile dashboard sections"
            className="ds-theme-transition flex lg:hidden flex-wrap gap-1.5 rounded-2xl border p-1.5"
            style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
          >
            {navItems.map((item) => {
              const active = navView === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setNavView(item.key)}
                  className="ds-theme-transition flex-1 min-w-[120px] inline-flex items-center justify-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold cursor-pointer"
                  style={{
                    backgroundColor: active ? "var(--ds-surface-2)" : "transparent",
                    color: active ? "var(--ds-accent)" : "var(--ds-text-muted)",
                  }}
                >
                  {item.icon}
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Error Banner */}
          {error && (
            <div className="rounded-2xl border border-rose-500/40 bg-rose-500/10 p-4 flex items-start gap-3 text-rose-400">
              <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
              <div className="text-xs sm:text-sm">
                <p className="font-bold">API Error</p>
                <p className="mt-0.5 opacity-90">{error}</p>
              </div>
            </div>
          )}

          {/* Loading State */}
          {loading && !analysis ? (
            <div
              className="rounded-2xl border p-12 flex flex-col items-center justify-center gap-3"
              style={{ backgroundColor: "var(--ds-surface)", borderColor: "var(--ds-border)" }}
            >
              <Loader2 className="h-7 w-7 animate-spin" style={{ color: "var(--ds-accent)" }} />
              <p className="text-sm font-medium" style={{ color: "var(--ds-text-muted)" }}>
                {t("calculating")}...
              </p>
            </div>
          ) : analysis ? (
            <div className={loading ? "opacity-75 transition-opacity" : ""}>
              {navView === "overview" && (
                <OverviewView data={analysis} points={points} stateLabels={stateLabels} theme={theme} t={t} />
              )}
              {navView === "replay" && <ReplayView points={points} stateLabels={stateLabels} t={t} />}
              {navView === "alerts" && (
                <AlertsView
                  data={analysis}
                  lang={lang}
                  stateLabels={stateLabels}
                  searchQuery={searchQuery}
                  onSearchChange={setSearchQuery}
                  t={t}
                />
              )}
              {navView === "experiments" && (
                <ExperimentsView data={analysis} experiments={experiments} t={t} />
              )}
            </div>
          ) : null}
        </main>
      </div>
    </div>
  );
}
