import { Link } from "react-router-dom";

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-md px-4 py-20 text-center space-y-4">
      <h1 className="text-2xl font-semibold text-[var(--text-primary)]">
        Page not found
      </h1>
      <p className="text-sm text-[var(--text-muted)]">
        The page you requested does not exist.
      </p>
      <Link
        to="/"
        className="inline-flex items-center justify-center rounded-md bg-[#1d4ed8] px-4 py-2 text-sm font-medium text-white hover:bg-[#1e40af] dark:bg-[#3b82f6] dark:text-[#0b1120]"
      >
        Return home
      </Link>
    </div>
  );
}
