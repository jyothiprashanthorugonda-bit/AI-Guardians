import { forwardRef, type InputHTMLAttributes } from "react";

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
  hint?: string;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, id, error, hint, className = "", ...props }, ref) => {
    const inputId = id ?? props.name;
    const describedBy = [
      hint && inputId ? `${inputId}-hint` : null,
      error && inputId ? `${inputId}-error` : null,
    ]
      .filter(Boolean)
      .join(" ");

    return (
      <div className="space-y-1.5">
        <label
          htmlFor={inputId}
          className="block text-sm font-medium text-[var(--text-primary)]"
        >
          {label}
        </label>
        <input
          ref={ref}
          id={inputId}
          aria-invalid={Boolean(error)}
          aria-describedby={describedBy || undefined}
          className={`obsidian-well w-full rounded-2xl px-3.5 py-2.5 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-colors ${
            error ? "!border-[#f87171]" : "hover:border-[var(--border-strong)]"
          } ${className}`}
          {...props}
        />
        {hint && !error && (
          <p
            id={`${inputId}-hint`}
            className="text-xs text-[var(--text-muted)]"
          >
            {hint}
          </p>
        )}
        {error && (
          <p
            id={`${inputId}-error`}
            role="alert"
            className="text-xs font-medium text-[#b91c1c] dark:text-[#fca5a5]"
          >
            {error}
          </p>
        )}
      </div>
    );
  },
);

Input.displayName = "Input";
