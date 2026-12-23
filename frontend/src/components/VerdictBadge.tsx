import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  XCircle,
} from "lucide-react";
import type { Verdict } from "../types/api";

const VERDICT_META: Record<
  Verdict,
  { label: string; classes: string; icon: typeof CheckCircle2 }
> = {
  TRUE: {
    label: "True",
    classes:
      "border-[#4ade80]/50 bg-[#f0fdf4] text-[#14532d] dark:border-[#4ade80]/35 dark:bg-[#07291c]/70 dark:text-[#bbf7d0]",
    icon: CheckCircle2,
  },
  MISLEADING: {
    label: "Misleading",
    classes:
      "border-[#fb923c]/55 bg-[#fff7ed] text-[#7c2d12] dark:border-[#fb923c]/40 dark:bg-[#3a1a0e]/70 dark:text-[#fed7aa]",
    icon: AlertTriangle,
  },
  FALSE: {
    label: "False",
    classes:
      "border-[#fb7185]/55 bg-[#fef2f2] text-[#7f1d1d] dark:border-[#fb7185]/40 dark:bg-[#361019]/70 dark:text-[#fecdd3]",
    icon: XCircle,
  },
  INSUFFICIENT_EVIDENCE: {
    label: "Insufficient Evidence",
    classes:
      "border-[#60a5fa]/40 bg-[#eff6ff] text-[#1e3a8a] dark:border-[#60a5fa]/35 dark:bg-[#102448]/70 dark:text-[#bfdbfe]",
    icon: HelpCircle,
  },
};

export function VerdictBadge({
  verdict,
  size = "md",
}: {
  verdict: Verdict;
  size?: "sm" | "md" | "lg";
}) {
  const meta = VERDICT_META[verdict];
  const Icon = meta.icon;
  const sizeClass =
    size === "lg"
      ? "px-4 py-2 text-base font-bold gap-2"
      : size === "sm"
        ? "px-2.5 py-0.5 text-xs font-medium gap-1"
        : "px-3 py-1 text-xs font-semibold gap-1.5";
  const iconClass = size === "lg" ? "h-5 w-5" : "h-3.5 w-3.5";

  return (
    <span
      className={`inline-flex items-center rounded-full border backdrop-blur-md ${meta.classes} ${sizeClass}`}
    >
      <Icon className={`${iconClass} shrink-0`} aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
}
