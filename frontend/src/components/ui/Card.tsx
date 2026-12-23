import type { ReactNode } from "react";

type CardTint = "default" | "blue" | "amber" | "violet";

const tintClass: Record<CardTint, string> = {
  default: "obsidian-card",
  blue: "glass-tint-blue",
  amber: "glass-tint-amber",
  violet: "glass-tint-violet",
};

export function Card({
  children,
  className = "",
  tint = "default",
}: {
  children: ReactNode;
  className?: string;
  tint?: CardTint;
}) {
  return (
    <div className={`${tintClass[tint]} rounded-[22px] ${className}`}>
      {children}
    </div>
  );
}

export function Spinner({ label = "Loading..." }: { label?: string }) {
  return (
    <div
      className="flex items-center justify-center gap-2.5 py-12 text-sm text-[var(--text-muted)]"
      role="status"
      aria-live="polite"
    >
      <span
        className="h-4 w-4 animate-spin rounded-full border-2 border-[var(--border-strong)] border-t-[var(--brand)]"
        aria-hidden="true"
      />
      <span>{label}</span>
    </div>
  );
}
