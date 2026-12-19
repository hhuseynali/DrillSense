import React from "react";
import type { LanguageCode, ThemeMode } from "@/types/drillsense";

export function DrillSenseLogo({ theme }: { theme: ThemeMode }) {
  const isLight = theme === "light";
  const accent = isLight ? "#16A34A" : "#9DE47C";
  const textFill = isLight ? "#141518" : "#F5F6F8";
  const subFill = isLight ? "#5E626C" : "#8E929B";
  const dotCore = isLight ? "#FFFFFF" : "#121316";

  return (
    <div className="inline-flex items-center gap-2.5 select-none" aria-label="DrillSense Physics-Informed AI">
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" className="h-9 w-9 shrink-0" aria-hidden="true">
        <path
          d="M18 3C18 3 8.5 13.4 8.5 21.2C8.5 26.8 12.8 31.5 18 31.5C23.2 31.5 27.5 26.8 27.5 21.2C27.5 13.4 18 3 18 3Z"
          fill={accent}
        />
        <path
          d="M18 11.5L22.2 21.2L18 28.4L13.8 21.2L18 11.5Z"
          fill={dotCore}
          fillOpacity={isLight ? 0.25 : 0.22}
        />
        <circle cx="18" cy="21.5" r="3.4" fill={dotCore} />
      </svg>
      <div className="flex flex-col leading-none">
        <span
          className="text-[19px] font-extrabold tracking-tight"
          style={{ color: textFill }}
        >
          drillsense<span style={{ color: accent }}>.</span>
        </span>
        <span
          className="mt-1 text-[9px] font-semibold uppercase tracking-[0.18em]"
          style={{ color: subFill }}
        >
          Physics-Informed AI
        </span>
      </div>
    </div>
  );
}

export function DrillSenseCompactIcon({ theme = "dark" }: { theme?: ThemeMode }) {
  const isLight = theme === "light";
  const accent = isLight ? "#16A34A" : "#9DE47C";
  const dotCore = isLight ? "#FFFFFF" : "#121316";
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36" className="h-9 w-9 shrink-0" aria-hidden="true">
      <path
        d="M18 3C18 3 8.5 13.4 8.5 21.2C8.5 26.8 12.8 31.5 18 31.5C23.2 31.5 27.5 26.8 27.5 21.2C27.5 13.4 18 3 18 3Z"
        fill={accent}
      />
      <circle cx="18" cy="21.5" r="3.4" fill={dotCore} />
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
