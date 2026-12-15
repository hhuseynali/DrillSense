import React from "react";
import type { LanguageCode, ThemeMode } from "@/types/drillsense";

export function DrillSenseLogo({ theme }: { theme: ThemeMode }) {
  if (theme === "light") {
    return (
      <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 260 54"
        className="h-11 w-auto max-w-full select-none"
        aria-label="DrillSense Physics-Informed AI"
      >
        <defs>
          <linearGradient id="dsBgLight" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#FFFFFF" />
            <stop offset="100%" stopColor="#F1F5F9" />
          </linearGradient>
          <linearGradient id="dsSenseLight" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#0F766E" />
            <stop offset="100%" stopColor="#0284C7" />
          </linearGradient>
          <linearGradient id="dsEmblemLight" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#CCFBF1" />
            <stop offset="100%" stopColor="#E0F2FE" />
          </linearGradient>
        </defs>
        <rect
          x="0.75"
          y="0.75"
          width="258.5"
          height="52.5"
          rx="12"
          fill="url(#dsBgLight)"
          stroke="#CBD5E1"
          strokeWidth="1.25"
        />
        <path d="M 12 0.75 L 92 0.75" stroke="#0F766E" strokeWidth="2.2" strokeLinecap="round" />
        <g transform="translate(8,8)">
          <rect x="0" y="0" width="38" height="38" rx="9" fill="url(#dsEmblemLight)" stroke="#99F6E4" strokeWidth="1" />
          <circle cx="19" cy="19" r="14" fill="none" stroke="#0F766E" strokeWidth="1.3" strokeOpacity="0.35" />
          <circle
            cx="19"
            cy="19"
            r="10.2"
            fill="none"
            stroke="#0284C7"
            strokeWidth="1.25"
            strokeDasharray="4.5 3.2"
            strokeOpacity="0.8"
          />
          <polygon points="19,4.5 25.5,19 19,33.5 12.5,19" fill="#0F766E" />
          <polygon points="19,9.5 22,19 19,28.5 16,19" fill="#F0FDFA" />
          <polyline
            points="6,19 12,19 14.5,15.5 17.5,22.5 20.5,16 23,19 32,19"
            fill="none"
            stroke="#0284C7"
            strokeWidth="1.3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="19" cy="19" r="2.2" fill="#0F172A" />
        </g>
        <text
          x="56"
          y="26.5"
          fontFamily="Inter, Segoe UI, Arial, sans-serif"
          fontSize="19"
          fontWeight="800"
          fill="#0F172A"
          letterSpacing="0.2"
        >
          Drill<tspan fill="url(#dsSenseLight)">Sense</tspan>
        </text>
        <circle cx="59.5" cy="38.5" r="2.6" fill="#0F766E" />
        <text
          x="66.5"
          y="41.5"
          fontFamily="Inter, Segoe UI, Arial, sans-serif"
          fontSize="8.8"
          fontWeight="600"
          fill="#475569"
          letterSpacing="1.6"
        >
          PHYSICS-INFORMED AI
        </text>
      </svg>
    );
  }

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 260 54"
      className="h-11 w-auto max-w-full select-none"
      aria-label="DrillSense Physics-Informed AI"
    >
      <defs>
        <linearGradient id="dsBgDark" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#0A1326" />
          <stop offset="100%" stopColor="#111E38" />
        </linearGradient>
        <linearGradient id="dsBorderDark" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#14B8A6" stopOpacity="0.55" />
          <stop offset="100%" stopColor="#38BDF8" stopOpacity="0.4" />
        </linearGradient>
        <linearGradient id="dsSenseDark" x1="0%" y1="0%" x2="100%" y2="0%">
          <stop offset="0%" stopColor="#2DD4BF" />
          <stop offset="100%" stopColor="#38BDF8" />
        </linearGradient>
        <radialGradient id="dsEmblemGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#14B8A6" stopOpacity="0.28" />
          <stop offset="100%" stopColor="#14B8A6" stopOpacity="0" />
        </radialGradient>
      </defs>
      <rect
        x="0.75"
        y="0.75"
        width="258.5"
        height="52.5"
        rx="12"
        fill="url(#dsBgDark)"
        stroke="url(#dsBorderDark)"
        strokeWidth="1.25"
      />
      <g transform="translate(8,8)">
        <rect x="0" y="0" width="38" height="38" rx="9" fill="#070E1D" stroke="#1E293B" strokeWidth="1" />
        <circle cx="19" cy="19" r="17" fill="url(#dsEmblemGlow)" />
        <circle cx="19" cy="19" r="14" fill="none" stroke="#14B8A6" strokeWidth="1.3" strokeOpacity="0.45" />
        <circle
          cx="19"
          cy="19"
          r="10.2"
          fill="none"
          stroke="#38BDF8"
          strokeWidth="1.25"
          strokeDasharray="4.5 3.2"
          strokeOpacity="0.85"
        />
        <polygon points="19,4.5 25.5,19 19,33.5 12.5,19" fill="#14B8A6" />
        <polygon points="19,9.5 22,19 19,28.5 16,19" fill="#070E1D" />
        <polyline
          points="6,19 12,19 14.5,15.5 17.5,22.5 20.5,16 23,19 32,19"
          fill="none"
          stroke="#38BDF8"
          strokeWidth="1.3"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeOpacity="0.9"
        />
        <circle cx="19" cy="19" r="2.2" fill="#E0F2FE" />
      </g>
      <text
        x="56"
        y="26.5"
        fontFamily="Inter, Segoe UI, Arial, sans-serif"
        fontSize="19"
        fontWeight="800"
        fill="#F8FAFC"
        letterSpacing="0.2"
      >
        Drill<tspan fill="url(#dsSenseDark)">Sense</tspan>
      </text>
      <circle cx="59.5" cy="38.5" r="2.6" fill="#14B8A6" />
      <text
        x="66.5"
        y="41.5"
        fontFamily="Inter, Segoe UI, Arial, sans-serif"
        fontSize="8.8"
        fontWeight="600"
        fill="#94A3B8"
        letterSpacing="1.6"
      >
        PHYSICS-INFORMED AI
      </text>
    </svg>
  );
}

export function DrillSenseCompactIcon() {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 38 38" className="h-9 w-9 shrink-0" aria-hidden="true">
      <rect x="0" y="0" width="38" height="38" rx="9" fill="#070E1D" stroke="#1E293B" strokeWidth="1" />
      <circle cx="19" cy="19" r="14" fill="none" stroke="#14B8A6" strokeWidth="1.3" strokeOpacity="0.55" />
      <circle cx="19" cy="19" r="10.2" fill="none" stroke="#38BDF8" strokeWidth="1.25" strokeDasharray="4.5 3.2" />
      <polygon points="19,4.5 25.5,19 19,33.5 12.5,19" fill="#14B8A6" />
      <polygon points="19,9.5 22,19 19,28.5 16,19" fill="#070E1D" />
      <circle cx="19" cy="19" r="2.2" fill="#E0F2FE" />
    </svg>
  );
}

export function FlagSvg({ lang, className = "w-[18px] h-[12px]" }: { lang: LanguageCode; className?: string }) {
  switch (lang) {
    case "az":
      return (
        <svg viewBox="0 0 18 12" className={`${className} rounded-[2px] shrink-0 shadow-xs`} aria-hidden="true">
          <clipPath id="flagAz">
            <rect width="18" height="12" rx="2" />
          </clipPath>
          <g clipPath="url(#flagAz)">
            <rect width="18" height="4" fill="#00B5E2" />
            <rect y="4" width="18" height="4" fill="#EF3340" />
            <rect y="8" width="18" height="4" fill="#509E2F" />
            <circle cx="8.4" cy="6" r="2.1" fill="#FFFFFF" />
            <circle cx="9.0" cy="6" r="1.7" fill="#EF3340" />
            <polygon
              points="10.8,5.1 11.1,5.8 11.8,5.8 11.2,6.2 11.5,6.9 10.8,6.5 10.1,6.9 10.4,6.2 9.8,5.8 10.5,5.8"
              fill="#FFFFFF"
            />
          </g>
        </svg>
      );
    case "en":
      return (
        <svg viewBox="0 0 18 12" className={`${className} rounded-[2px] shrink-0 shadow-xs`} aria-hidden="true">
          <clipPath id="flagEn">
            <rect width="18" height="12" rx="2" />
          </clipPath>
          <g clipPath="url(#flagEn)">
            <rect width="18" height="12" fill="#012169" />
            <path d="M0,0 L18,12 M18,0 L0,12" stroke="#FFFFFF" strokeWidth="2.4" />
            <path d="M0,0 L18,12 M18,0 L0,12" stroke="#C8102E" strokeWidth="1.2" />
            <path d="M9,0 V12 M0,6 H18" stroke="#FFFFFF" strokeWidth="4" />
            <path d="M9,0 V12 M0,6 H18" stroke="#C8102E" strokeWidth="2.4" />
          </g>
        </svg>
      );
    case "ru":
      return (
        <svg viewBox="0 0 18 12" className={`${className} rounded-[2px] shrink-0 shadow-xs`} aria-hidden="true">
          <clipPath id="flagRu">
            <rect width="18" height="12" rx="2" />
          </clipPath>
          <g clipPath="url(#flagRu)">
            <rect width="18" height="4" fill="#FFFFFF" />
            <rect y="4" width="18" height="4" fill="#0039A6" />
            <rect y="8" width="18" height="4" fill="#D52B1E" />
            <rect width="18" height="12" rx="2" fill="none" stroke="#CBD5E1" strokeWidth="0.8" />
          </g>
        </svg>
      );
    case "tr":
      return (
        <svg viewBox="0 0 18 12" className={`${className} rounded-[2px] shrink-0 shadow-xs`} aria-hidden="true">
          <clipPath id="flagTr">
            <rect width="18" height="12" rx="2" />
          </clipPath>
          <g clipPath="url(#flagTr)">
            <rect width="18" height="12" fill="#E30A17" />
            <circle cx="7.2" cy="6" r="3" fill="#FFFFFF" />
            <circle cx="8.0" cy="6" r="2.4" fill="#E30A17" />
            <polygon
              points="11.2,4.7 11.6,5.6 12.5,5.6 11.8,6.2 12.1,7.1 11.2,6.5 10.3,7.1 10.6,6.2 9.9,5.6 10.8,5.6"
              fill="#FFFFFF"
            />
          </g>
        </svg>
      );
  }
}
