"use client";

import React, { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Menu, Moon, PanelLeftClose, PanelLeftOpen, Search, Sun, X } from "lucide-react";
import { FlagSvg } from "@/components/BrandAssets";
import { LANGUAGE_OPTIONS } from "@/lib/constants";
import type { LanguageCode, ThemeMode } from "@/types/drillsense";

interface TopBarProps {
  lang: LanguageCode;
  onChangeLang: (lang: LanguageCode) => void;
  theme: ThemeMode;
  onToggleTheme: () => void;
  sidebarCollapsed: boolean;
  onToggleSidebar: () => void;
  onOpenMobileSidebar: () => void;
  themeLabel: string;
  searchQuery?: string;
  onSearchChange?: (q: string) => void;
  searchPlaceholder?: string;
}

export function TopBar({
  lang,
  onChangeLang,
  theme,
  onToggleTheme,
  sidebarCollapsed,
  onToggleSidebar,
  onOpenMobileSidebar,
  themeLabel,
  searchQuery = "",
  onSearchChange,
  searchPlaceholder = "Search DrillSense telemetry, events...",
}: TopBarProps) {
  const [langOpen, setLangOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setLangOpen(false);
      }
    }
    function handleEscape(e: KeyboardEvent) {
      if (e.key === "Escape") setLangOpen(false);
    }
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleEscape, true);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleEscape, true);
    };
  }, []);

  const currentLang = LANGUAGE_OPTIONS.find((l) => l.code === lang) ?? LANGUAGE_OPTIONS[0];

  return (
    <header
      className="ds-theme-transition sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b px-4 sm:px-6 lg:px-8 backdrop-blur-md"
      style={{
        backgroundColor: "var(--ds-header-bg)",
        borderColor: "var(--ds-border)",
      }}
    >
      <div className="flex items-center gap-3 flex-1 min-w-0 max-w-xl">
        <button
          type="button"
          onClick={onOpenMobileSidebar}
          className="ds-theme-transition inline-flex lg:hidden items-center justify-center rounded-xl border p-2 hover:opacity-85 cursor-pointer shrink-0"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border)",
            color: "var(--ds-text)",
          }}
          aria-label="Open navigation sidebar"
        >
          <Menu className="h-4 w-4" />
        </button>

        <button
          type="button"
          onClick={onToggleSidebar}
          className="ds-theme-transition hidden lg:inline-flex items-center justify-center rounded-xl border p-2 hover:opacity-85 cursor-pointer shrink-0"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border)",
            color: "var(--ds-text-muted)",
          }}
          title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {sidebarCollapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
        </button>

        {/* UI Fry-style rounded search bar */}
        <div
          className="ds-theme-transition hidden sm:flex flex-1 items-center gap-2 rounded-xl border px-3.5 py-2"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border)",
          }}
        >
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange?.(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape" && searchQuery) {
                onSearchChange?.("");
              }
            }}
            placeholder={searchPlaceholder}
            className="w-full bg-transparent text-xs outline-none placeholder:opacity-70"
            style={{ color: "var(--ds-text)" }}
          />
          {searchQuery.length > 0 && (
            <button
              type="button"
              onClick={() => onSearchChange?.("")}
              className="rounded p-0.5 hover:opacity-80 cursor-pointer shrink-0"
              style={{ color: "var(--ds-text-muted)" }}
              aria-label="Clear search"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
          <Search className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--ds-text-muted)" }} />
        </div>
      </div>

      {/* Top-right quick controls: Vertical flag language dropdown + 1-click Dark/Light toggle */}
      <div className="flex items-center gap-2.5 shrink-0">
        <div className="relative" ref={dropdownRef}>
          <button
            type="button"
            onClick={() => setLangOpen((prev) => !prev)}
            aria-expanded={langOpen}
            aria-haspopup="menu"
            className="ds-theme-transition inline-flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-semibold hover:-translate-y-0.5 active:scale-[0.98] cursor-pointer"
            style={{
              backgroundColor: "var(--ds-surface)",
              borderColor: langOpen ? "var(--ds-border-strong)" : "var(--ds-border)",
              color: "var(--ds-text)",
            }}
          >
            <FlagSvg lang={currentLang.code} />
            <span>{currentLang.short}</span>
            <ChevronDown
              className={`h-3.5 w-3.5 transition-transform duration-200 ${langOpen ? "rotate-180" : ""}`}
              style={{ color: "var(--ds-text-muted)" }}
            />
          </button>

          {langOpen && (
            <div
              role="menu"
              aria-label="Select language"
              className="ds-pop-in absolute right-0 mt-2 w-48 flex flex-col gap-1 rounded-2xl border p-1.5 shadow-xl z-50"
              style={{
                backgroundColor: "var(--ds-surface)",
                borderColor: "var(--ds-border-strong)",
                boxShadow: "var(--ds-shadow)",
              }}
            >
              {LANGUAGE_OPTIONS.map((opt) => {
                const active = opt.code === lang;
                return (
                  <button
                    key={opt.code}
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      onChangeLang(opt.code);
                      setLangOpen(false);
                    }}
                    className="ds-theme-transition flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-left text-xs font-medium cursor-pointer"
                    style={{
                      backgroundColor: active ? "var(--ds-accent-soft)" : "transparent",
                      color: active ? "var(--ds-accent)" : "var(--ds-text)",
                    }}
                  >
                    <span className="flex items-center gap-2.5">
                      <FlagSvg lang={opt.code} />
                      <span className="font-semibold">{opt.short}</span>
                      <span style={{ color: "var(--ds-text-muted)" }}>{opt.name}</span>
                    </span>
                    {active && <Check className="h-3.5 w-3.5" style={{ color: "var(--ds-accent)" }} />}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={onToggleTheme}
          aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
          className="ds-theme-transition inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold hover:-translate-y-0.5 active:scale-[0.98] cursor-pointer"
          style={{
            backgroundColor: "var(--ds-surface)",
            borderColor: "var(--ds-border)",
            color: "var(--ds-text)",
          }}
        >
          {theme === "dark" ? (
            <Sun className="h-3.5 w-3.5" style={{ color: "#E2E8A4" }} />
          ) : (
            <Moon className="h-3.5 w-3.5" style={{ color: "#5E626C" }} />
          )}
          <span className="hidden sm:inline">{themeLabel}</span>
        </button>
      </div>
    </header>
  );
}
