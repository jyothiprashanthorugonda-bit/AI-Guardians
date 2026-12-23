import { ShieldCheck } from "lucide-react";

export function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5 font-semibold tracking-tight text-[var(--text-primary)]">
      <span className="nav-active-glow flex h-10 w-10 items-center justify-center rounded-xl">
        <ShieldCheck className="h-5 w-5" aria-hidden="true" />
      </span>
      {!compact && (
        <span className="text-base font-semibold tracking-wide">
          Veritas<span className="text-[var(--brand)]">AI</span>
        </span>
      )}
    </span>
  );
}
