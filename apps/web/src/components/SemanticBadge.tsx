import React from "react";

export type BadgeTone = "blue" | "green" | "slate" | "orange" | "red";

const TONE_CLASSES: Record<BadgeTone, string> = {
  green:
    "bg-green-600/12 text-green-700 border-green-600/30 dark:bg-[#9DE47C]/15 dark:text-[#9DE47C] dark:border-[#9DE47C]/35",
  blue:
    "bg-amber-500/12 text-amber-800 border-amber-500/30 dark:bg-[#E2E8A4]/14 dark:text-[#E2E8A4] dark:border-[#E2E8A4]/35",
  orange:
    "bg-orange-500/12 text-orange-700 border-orange-500/30 dark:bg-[#F4BFA8]/14 dark:text-[#F4BFA8] dark:border-[#F4BFA8]/35",
  red:
    "bg-rose-500/12 text-rose-700 border-rose-500/30 dark:bg-[#F77A7E]/16 dark:text-[#F77A7E] dark:border-[#F77A7E]/38",
  slate:
    "bg-neutral-500/10 text-neutral-700 border-neutral-400/35 dark:bg-white/6 dark:text-[#CBD0DA] dark:border-white/12",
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
