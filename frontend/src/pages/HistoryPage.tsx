import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, ChevronLeft, ChevronRight, Search, Trash2 } from "lucide-react";
import { api, ApiClientError } from "../lib/api";
import type { HistoryResponse, Report } from "../types/api";
import { VerdictBadge } from "../components/VerdictBadge";
import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card, Spinner } from "../components/ui/Card";

const PAGE_SIZE = 10;

export function HistoryPage() {
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [verdictFilter, setVerdictFilter] = useState("ALL");
  const [page, setPage] = useState(1);

  const [data, setData] = useState<HistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [confirmDelete, setConfirmDelete] = useState<Report | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getHistory({
        page,
        page_size: PAGE_SIZE,
        q: submittedQuery,
        verdict: verdictFilter,
      });
      setData(res);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Could not load verification history.",
      );
    } finally {
      setLoading(false);
    }
  }, [page, submittedQuery, verdictFilter]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const handleSearchSubmit = (e: FormEvent) => {
    e.preventDefault();
    setPage(1);
    setSubmittedQuery(query.trim());
  };

  const handleDelete = async () => {
    if (!confirmDelete) return;
    setDeleting(true);
    try {
      await api.deleteReport(confirmDelete.id);
      setConfirmDelete(null);
      await loadHistory();
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Could not delete report.",
      );
      setConfirmDelete(null);
    } finally {
      setDeleting(false);
    }
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
          History
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Search, filter, open, or delete your past verification reports.
        </p>
      </div>

      <Card className="p-4">
        <form
          onSubmit={handleSearchSubmit}
          className="flex flex-col gap-3 sm:flex-row sm:items-center"
        >
          <div className="relative flex-1">
            <label htmlFor="history-search" className="sr-only">
              Search captions
            </label>
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]"
              aria-hidden="true"
            />
            <input
              id="history-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by caption text..."
              className="obsidian-well w-full rounded-full py-2.5 pl-9 pr-4 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
            />
          </div>

          <div className="flex items-center gap-2">
            <label htmlFor="history-verdict" className="sr-only">
              Filter by verdict
            </label>
            <select
              id="history-verdict"
              value={verdictFilter}
              onChange={(e) => {
                setPage(1);
                setVerdictFilter(e.target.value);
              }}
              className="obsidian-well rounded-full px-3.5 py-2.5 text-sm text-[var(--text-primary)]"
            >
              <option value="ALL">All verdicts</option>
              <option value="TRUE">True</option>
              <option value="MISLEADING">Misleading</option>
              <option value="FALSE">False</option>
              <option value="INSUFFICIENT_EVIDENCE">Insufficient Evidence</option>
              <option value="FAILED">Failed</option>
            </select>
            <Button type="submit" variant="secondary">
              Search
            </Button>
          </div>
        </form>
      </Card>

      {error && <Alert variant="error">{error}</Alert>}

      {loading ? (
        <Spinner label="Loading history..." />
      ) : !data || data.items.length === 0 ? (
        <Card className="p-10 text-center space-y-2">
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            No matching reports
          </h2>
          <p className="text-sm text-[var(--text-muted)]">
            {submittedQuery || verdictFilter !== "ALL"
              ? "Try clearing your search query or verdict filter."
              : "Verify an image to create your first report."}
          </p>
        </Card>
      ) : (
        <div className="space-y-4">
          <ul className="space-y-3">
            {data.items.map((report) => (
              <li key={report.id}>
                <Card className="p-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0 space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      {report.status === "FAILED" ? (
                        <span className="inline-flex items-center gap-1 rounded-md border border-[#fca5a5] bg-[#fef2f2] px-2 py-0.5 text-xs font-medium text-[#7f1d1d] dark:border-[#991b1b] dark:bg-[#450a0a]/60 dark:text-[#fecaca]">
                          <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                          Failed
                        </span>
                      ) : report.verdict ? (
                        <VerdictBadge verdict={report.verdict} size="sm" />
                      ) : (
                        <span className="rounded-md bg-[var(--bg-surface-muted)] px-2 py-0.5 text-xs font-medium text-[var(--text-secondary)]">
                          {report.status}
                        </span>
                      )}
                      {report.mode === "DEVELOPMENT" && (
                        <span className="rounded bg-[#fffbeb] px-1.5 py-0.5 text-[11px] font-medium text-[#78350f] dark:bg-[#451a03]/60 dark:text-[#fde68a]">
                          DEV
                        </span>
                      )}
                      <span className="text-xs text-[var(--text-muted)]">
                        {new Date(report.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="truncate text-sm font-medium text-[var(--text-primary)]">
                      {report.caption}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <Link
                      to={`/reports/${encodeURIComponent(report.id)}`}
                      className="obsidian-well rounded-full px-3.5 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--border-strong)]"
                    >
                      Open
                    </Link>
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Delete report ${report.caption}`}
                      onClick={() => setConfirmDelete(report)}
                    >
                      <Trash2 className="h-4 w-4 text-[#b91c1c] dark:text-[#f87171]" />
                    </Button>
                  </div>
                </Card>
              </li>
            ))}
          </ul>

          <div className="flex items-center justify-between text-sm text-[var(--text-muted)]">
            <span>
              Showing {data.items.length} of {data.total} reports (Page {page} of{" "}
              {totalPages})
            </span>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                <span>Previous</span>
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
              >
                <span>Next</span>
                <ChevronRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </div>
      )}

      {confirmDelete && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-dialog-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
        >
          <Card className="w-full max-w-md p-6 space-y-4">
            <h2
              id="delete-dialog-title"
              className="text-lg font-semibold text-[var(--text-primary)]"
            >
              Delete verification report?
            </h2>
            <p className="text-sm text-[var(--text-secondary)]">
              This permanently removes the report and its collected evidence.
            </p>
            <div className="flex justify-end gap-2">
              <Button
                variant="secondary"
                onClick={() => setConfirmDelete(null)}
              >
                Cancel
              </Button>
              <Button variant="danger" loading={deleting} onClick={handleDelete}>
                Delete report
              </Button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
