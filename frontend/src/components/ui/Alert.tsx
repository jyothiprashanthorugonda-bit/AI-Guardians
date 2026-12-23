import type { ReactNode } from "react";
import { AlertCircle, CheckCircle2, Info, TriangleAlert } from "lucide-react";

type AlertVariant = "info" | "success" | "warning" | "error";

const styles: Record<AlertVariant, string> = {
  info: "border-[#60a5fa]/40 bg-[#eff6ff]/90 text-[#1e3a8a] dark:border-[#3b82f6]/35 dark:bg-[#0f254d]/55 dark:text-[#dbeafe]",
  success:
    "border-[#4ade80]/50 bg-[#f0fdf4]/90 text-[#14532d] dark:border-[#22c55e]/35 dark:bg-[#062c1c]/55 dark:text-[#dcfce7]",
  warning:
    "border-[#fb923c]/50 bg-[#fff7ed]/90 text-[#7c2d12] dark:border-[#fb923c]/35 dark:bg-[#3a1a0e]/55 dark:text-[#fed7aa]",
  error:
    "border-[#f87171]/50 bg-[#fef2f2]/90 text-[#7f1d1d] dark:border-[#f87171]/35 dark:bg-[#3b0d14]/55 dark:text-[#fecaca]",
};

const icons: Record<AlertVariant, typeof Info> = {
  info: Info,
  success: CheckCircle2,
  warning: TriangleAlert,
  error: AlertCircle,
};

export function Alert({
  variant = "info",
  title,
  children,
}: {
  variant?: AlertVariant;
  title?: string;
  children: ReactNode;
}) {
  const Icon = icons[variant];
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`flex gap-3 rounded-2xl border px-4 py-3 text-sm backdrop-blur-md ${styles[variant]}`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div className="space-y-0.5 min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        <div className="break-words">{children}</div>
      </div>
    </div>
  );
}
