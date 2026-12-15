import React from "react";

export type BadgeTone = "blue" | "green" | "slate" | "orange" | "red";

const TONE_CLASSES: Record<BadgeTone, string> = {
  blue: "bg-sky-500/15 text-sky-700 border-sky-500/35 dark:bg-sky-500/20 dark:text-sky-300 dark:border-sky-400/40",
  green:
    "bg-emerald-500/15 text-emerald-700 border-emerald-500/35 dark:bg-emerald-500/20 dark:text-emerald-300 dark:border-emerald-400/40",
  slate:
    "bg-slate-500/12 text-slate-700 border-slate-400/40 dark:bg-slate-400/15 dark:text-slate-200 dark:border-slate-400/30",
  orange:
    "bg-amber-500/15 text-amber-800 border-amber-500/40 dark:bg-amber-500/20 dark:text-amber-300 dark:border-amber-400/40",
  red: "bg-rose-500/15 text-rose-700 border-rose-500/40 dark:bg-rose-500/20 dark:text-rose-300 dark:border-rose-400/40",
};

interface SemanticBadgeProps {
  tone: BadgeTone;
  icon?: React.ReactNode;
  children: React.ReactNode;
}

export function SemanticBadge({ tone, icon, children }: SemanticBadgeProps) {
  return (
    <span
      className={`ds-theme-transition inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold tracking-wide ${TONE_CLASSES[tone]}`}
    >
      {icon}
      <span>{children}</span>
    </span>
  );
}
