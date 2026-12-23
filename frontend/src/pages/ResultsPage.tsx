import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  HelpCircle,
  Printer,
  RefreshCw,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { api, ApiClientError } from "../lib/api";
import { isSafeHttpUrl } from "../lib/urls";
import type {
  Evidence,
  EvidenceStrength,
  FindingStatus,
  PipelineStage,
  Report,
  Severity,
  Verdict,
} from "../types/api";
import { VerdictBadge } from "../components/VerdictBadge";
import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card, Spinner } from "../components/ui/Card";

const STAGES: Array<{ key: PipelineStage; label: string }> = [
  { key: "metadata", label: "Metadata & EXIF" },
  { key: "claims", label: "Claim extraction" },
  { key: "visual", label: "Visual analysis" },
  { key: "evidence", label: "Web evidence" },
  { key: "verdict", label: "Verdict engine" },
];

const VERDICT_DEFINITIONS: Record<Verdict, string> = {
  TRUE: "Two or more independent reliable sources support the claim, nothing about the image is inconsistent, and the image is tied to the event.",
  MISLEADING:
    "Reliable fetched evidence or a dated earlier appearance shows this image is from a different time, place, or context than claimed.",
  FALSE:
    "Two or more independent reliable sources with fetched content contradict the central claim.",
  INSUFFICIENT_EVIDENCE:
    "There is not enough reliable fetched evidence tied to this image—or credible sources conflict on both sides.",
};

const STRENGTH_LEVELS: Record<EvidenceStrength, number> = {
  NONE: 0,
  WEAK: 1,
  MODERATE: 2,
  STRONG: 3,
};

const SEVERITY_ORDER: Record<Severity, number> = {
  LOW: 1,
  MEDIUM: 2,
  HIGH: 3,
};

function formatLocalTimestamp(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function isReliableFetched(item: Evidence): boolean {
  return (
    (item.source_tier === "OFFICIAL" || item.source_tier === "TRUSTED_NEWS") &&
    item.content_fetched
  );
}

function ScoreDial({ score }: { score: number }) {
  const clamped = Math.max(0, Math.min(100, score));
  const radius = 38;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;

  return (
    <div className="obsidian-well relative flex h-28 w-28 shrink-0 items-center justify-center rounded-full">
      <svg
        className="absolute inset-0 h-full w-full -rotate-90"
        viewBox="0 0 100 100"
        aria-hidden="true"
      >
          <defs>
            <linearGradient id="score-arc" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#38bdf8" />
              <stop offset="50%" stopColor="#3b82f6" />
              <stop offset="100%" stopColor="#a855f7" />
            </linearGradient>
            <filter id="score-glow" x="-30%" y="-30%" width="160%" height="160%">
              <feGaussianBlur stdDeviation="3" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>
          <circle
            cx="50"
            cy="50"
            r={radius}
            fill="none"
            stroke="rgba(255,255,255,0.09)"
            strokeWidth="7"
          />
          <circle
            cx="50"
            cy="50"
            r={radius}
            fill="none"
            stroke="url(#score-arc)"
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            filter="url(#score-glow)"
          />
      </svg>
      <div className="text-center leading-none">
        <span className="text-2xl font-bold text-[var(--text-primary)]">
          {clamped}
        </span>
        <span className="block text-[10px] font-medium text-[var(--text-muted)]">
          / 100
        </span>
      </div>
    </div>
  );
}

function FindingStatusPill({ status }: { status: FindingStatus }) {
  if (status === "CONSISTENT") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#f0fdf4] px-2 py-0.5 text-[11px] font-semibold text-[#15803d] dark:bg-[#072919] dark:text-[#86efac]">
        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
        Consistent
      </span>
    );
  }
  if (status === "INCONSISTENT") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-[#fef2f2] px-2 py-0.5 text-[11px] font-semibold text-[#b91c1c] dark:bg-[#331010] dark:text-[#fca5a5]">
        <XCircle className="h-3 w-3" aria-hidden="true" />
        Inconsistent
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-surface-muted)] px-2 py-0.5 text-[11px] font-medium text-[var(--text-muted)]">
      <HelpCircle className="h-3 w-3" aria-hidden="true" />
      {status === "NOT_APPLICABLE" ? "N/A" : "Unknown"}
    </span>
  );
}

function EvidenceList({ title, items }: { title: string; items: Evidence[] }) {
  return (
    <div className="space-y-2.5">
      <h3 className="text-sm font-semibold text-[var(--text-primary)]">
        {title} ({items.length})
      </h3>
      {items.length === 0 ? (
        <p className="text-xs text-[var(--text-muted)]">None recorded.</p>
      ) : (
        <ul className="space-y-2.5">
          {items.map((item, idx) => (
            <li
              key={`${item.url}-${idx}`}
              className="obsidian-well rounded-2xl p-3.5 space-y-1.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                {isSafeHttpUrl(item.url) ? (
                  <a
                    href={item.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-sm font-medium text-[var(--brand)] hover:underline break-words"
                  >
                    <span>{item.title}</span>
                    <ExternalLink className="h-3.5 w-3.5 shrink-0" />
                  </a>
                ) : (
                  <span className="text-sm font-medium text-[var(--text-primary)]">
                    {item.title}
                  </span>
                )}
                <div className="flex flex-wrap gap-1.5 text-[11px] font-medium">
                  <span className="rounded-full bg-[var(--brand-tint)] px-2 py-0.5 text-[var(--brand)]">
                    {item.source_tier}
                  </span>
                  <span className="rounded-full bg-[var(--bg-surface-muted)] px-2 py-0.5 text-[var(--text-secondary)]">
                    {item.content_fetched ? "Page fetched" : "Snippet only"}
                  </span>
                </div>
              </div>
              <p className="text-xs text-[var(--text-muted)]">
                {item.publisher}
                {item.published_at ? ` · ${item.published_at}` : ""}
              </p>
              {item.snippet && (
                <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
                  {item.snippet}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function ResultsPage() {
  const { reportId } = useParams<{ reportId: string }>();
  const [report, setReport] = useState<Report | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!reportId) return;
    let active = true;
    let timer: number | undefined;
    let delayMs = 2000;

    const poll = async () => {
      try {
        const data = await api.getReport(reportId);
        if (!active) return;
        setReport(data);
        setError(null);
        setLoading(false);

        if (data.status === "PENDING" || data.status === "PROCESSING") {
          timer = window.setTimeout(poll, delayMs);
          delayMs = Math.min(Math.round(delayMs * 1.5), 10000);
        }
      } catch (err) {
        if (!active) return;
        setLoading(false);
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Could not load verification report.",
        );
      }
    };

    void poll();
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [reportId]);

  const handleDownloadJson = () => {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `veritasai-report-${report.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
        <Spinner label="Loading verification report..." />
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6 space-y-4">
        <Alert variant="error">{error ?? "Report not found."}</Alert>
        <Link
          to="/verify"
          className="obsidian-pill-btn inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold"
        >
          Start a new verification
        </Link>
      </div>
    );
  }

  const isRunning = report.status === "PENDING" || report.status === "PROCESSING";
  const currentStageIndex = report.stage
    ? STAGES.findIndex((s) => s.key === report.stage)
    : -1;

  const reliableSupporting = report.supporting_evidence.filter(isReliableFetched).length;
  const reliableContradicting = report.contradicting_evidence.filter(isReliableFetched).length;
  const allEvidence = [
    ...report.supporting_evidence,
    ...report.contradicting_evidence,
    ...report.other_evidence,
  ];
  const snippetOnlyCount = allEvidence.filter((e) => !e.content_fetched).length;
  const highestSeverity: Severity | null = report.discrepancies.reduce<Severity | null>(
    (acc, cur) =>
      acc === null || SEVERITY_ORDER[cur.severity] > SEVERITY_ORDER[acc]
        ? cur.severity
        : acc,
    null,
  );
  const strengthLevel = report.evidence_strength
    ? STRENGTH_LEVELS[report.evidence_strength]
    : 0;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-[var(--text-muted)]">
            <span className="h-0.5 w-5 rounded-full bg-[var(--brand)]" />
            <span>Report {report.id.slice(0, 8)}</span>
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-[var(--text-primary)]">
            Verification <span className="text-[var(--brand)]">Report</span>
          </h1>
          <p className="text-xs text-[var(--text-muted)]">
            Submitted: {formatLocalTimestamp(report.created_at)}
            {report.completed_at
              ? ` · Completed: ${formatLocalTimestamp(report.completed_at)}`
              : ""}
          </p>
        </div>

        <div className="no-print flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={handleDownloadJson}>
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Export JSON</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={() => window.print()}>
            <Printer className="h-4 w-4" aria-hidden="true" />
            <span>Print report</span>
          </Button>
        </div>
      </div>

      {report.mode === "DEVELOPMENT" && (
        <Alert variant="warning">
          Development mode: no real verification performed.
        </Alert>
      )}

      {isRunning && (
        <Card className="p-6 space-y-4">
          <div className="flex items-center gap-2.5 text-sm font-medium text-[var(--text-primary)]">
            <span
              className="h-4 w-4 animate-spin rounded-full border-2 border-[var(--border-strong)] border-t-[var(--brand)]"
              aria-hidden="true"
            />
            <span>
              Analysis {report.status.toLowerCase()}
              {report.stage ? ` — current stage: ${report.stage}` : ""}
            </span>
          </div>
          <ol className="grid gap-2.5 sm:grid-cols-5">
            {STAGES.map((stage, idx) => {
              const isCurrent = report.stage === stage.key;
              const isPast = currentStageIndex > idx;
              return (
                <li
                  key={stage.key}
                  className={`rounded-2xl border px-3 py-2.5 text-xs font-medium ${
                    isCurrent
                      ? "border-[var(--brand)] bg-[var(--brand-tint)] text-[var(--brand)]"
                      : isPast
                        ? "border-[#86efac]/60 bg-[#f0fdf4] text-[#14532d] dark:border-[#166534] dark:bg-[#072919] dark:text-[#bbf7d0]"
                        : "obsidian-well text-[var(--text-muted)]"
                  }`}
                >
                  {stage.label}
                </li>
              );
            })}
          </ol>
        </Card>
      )}

      {report.status === "FAILED" && (
        <Card className="border-[#fca5a5]/70 dark:border-[#991b1b] p-6 space-y-4">
          <div className="flex items-start gap-3">
            <AlertCircle
              className="mt-0.5 h-5 w-5 shrink-0 text-[#b91c1c] dark:text-[#f87171]"
              aria-hidden="true"
            />
            <div className="space-y-1">
              <h2 className="text-base font-semibold text-[#991b1b] dark:text-[#fca5a5]">
                Analysis failed
              </h2>
              <p className="text-sm text-[var(--text-secondary)]">
                {report.error?.message ??
                  "An unexpected system error interrupted analysis."}
              </p>
              {report.error?.code && (
                <p className="font-mono text-xs text-[var(--text-muted)]">
                  Code: {report.error.code}
                </p>
              )}
            </div>
          </div>
          <Link
            to="/verify"
            className="no-print obsidian-pill-btn inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Retry verification</span>
          </Link>
        </Card>
      )}

      {/* Top row: Image + Verdict / Score / Strength */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="p-5 space-y-3.5 lg:col-span-4">
          <div className="obsidian-well overflow-hidden rounded-2xl p-2">
            <img
              src={`/api/images/${encodeURIComponent(report.image_id)}`}
              alt="Submitted image for verification"
              className="w-full max-h-64 rounded-xl object-contain"
            />
          </div>
          <div className="space-y-1">
            <h2 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Submitted caption
            </h2>
            <p className="text-sm font-medium text-[var(--text-primary)] whitespace-pre-wrap break-words">
              {report.caption}
            </p>
          </div>
          {report.source_url && (
            <div className="space-y-0.5 text-xs">
              <span className="font-semibold text-[var(--text-muted)]">
                Source URL:{" "}
              </span>
              {isSafeHttpUrl(report.source_url) ? (
                <a
                  href={report.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-[var(--brand)] hover:underline break-all"
                >
                  {report.source_url}
                </a>
              ) : (
                <span className="text-[var(--text-secondary)] break-all">
                  {report.source_url}
                </span>
              )}
            </div>
          )}
        </Card>

        {report.status === "COMPLETED" && report.verdict && (
          <Card className="p-6 space-y-5 lg:col-span-8">
            <div className="grid gap-4 sm:grid-cols-12 sm:items-center">
              <div className="space-y-2 sm:col-span-7">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Verdict
                </p>
                <VerdictBadge verdict={report.verdict} size="lg" />
                <p className="text-xs leading-relaxed text-[var(--text-muted)]">
                  {VERDICT_DEFINITIONS[report.verdict]}
                </p>
              </div>

              {/* Score panel: dial ONLY when confidence is non-null */}
              <div className="sm:col-span-5 sm:flex sm:justify-end">
                {report.confidence !== null ? (
                  <div className="flex items-center gap-3.5">
                    <ScoreDial score={report.confidence} />
                    <div className="space-y-1 text-xs max-w-[160px]">
                      <p className="font-semibold text-[var(--text-primary)]">
                        Preliminary score (uncalibrated)
                      </p>
                      <p className="text-[11px] text-[var(--text-muted)]">
                        Not a probability of truth.
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="obsidian-well rounded-2xl p-4 space-y-1 text-xs w-full sm:max-w-[230px]">
                    <p className="font-semibold text-[var(--text-primary)]">
                      Score not assigned
                    </p>
                    <p className="text-[11px] leading-snug text-[var(--text-muted)]">
                      Only calculated for decisive live verdicts (TRUE, FALSE,
                      or MISLEADING). No number or gauge is shown here.
                    </p>
                  </div>
                )}
              </div>
            </div>

            {/* Evidence strength meter */}
            {report.evidence_strength && (
              <div className="obsidian-well rounded-2xl p-4 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-semibold text-[var(--text-primary)]">
                    Evidence strength
                  </span>
                  <span className="font-mono font-semibold text-[var(--accent-cyan)]">
                    {report.evidence_strength}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-1.5" aria-hidden="true">
                  {[1, 2, 3].map((tier) => (
                    <span
                      key={tier}
                      className={`h-2 rounded-full transition-colors ${
                        strengthLevel >= tier
                          ? "bg-gradient-to-r from-[#38bdf8] via-[#3b82f6] to-[#a855f7] shadow-[0_0_12px_rgba(59,130,246,0.4)]"
                          : "bg-[var(--bg-surface-muted)] opacity-50"
                      }`}
                    />
                  ))}
                </div>
                <p className="text-[11px] text-[var(--text-muted)]">
                  Based on the number of independent OFFICIAL or TRUSTED_NEWS
                  sources whose full page text was fetched and quote-verified.
                </p>
              </div>
            )}

            <div className="space-y-1.5">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                {report.summary}
              </h2>
              <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
                {report.explanation}
              </p>
            </div>

            {report.confidence !== null && (
              <p className="border-t border-[var(--border-subtle)] pt-3 text-[11px] text-[var(--text-muted)]">
                How this score is calculated: starts at 50, adds +10 for each
                independent reliable source beyond the first (max +30), adds +10
                if the image itself is tied to the finding, subtracts −10 per
                MEDIUM/HIGH discrepancy arguing against the verdict, and clamps
                to 0–95.
              </p>
            )}
          </Card>
        )}
      </div>

      {/* Verification Criteria Breakdown */}
      {report.status === "COMPLETED" && (
        <Card className="p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Decision criteria breakdown
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                Exact signals checked by the deterministic verdict engine.
              </p>
            </div>
            <span className="obsidian-well rounded-full px-3 py-1 font-mono text-[11px] font-semibold text-[var(--accent-cyan)]">
              Mode: {report.mode}
            </span>
          </div>

          <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 text-xs">
            <CriteriaTile
              label="Reliable supporting"
              value={`${reliableSupporting} fetched`}
              sub={`${report.supporting_evidence.length} total supporting`}
            />
            <CriteriaTile
              label="Reliable contradicting"
              value={`${reliableContradicting} fetched`}
              sub={`${report.contradicting_evidence.length} total contradicting`}
            />
            <CriteriaTile
              label="Snippet-only sources"
              value={String(snippetOnlyCount)}
              sub="Cannot decide a verdict alone"
            />
            <CriteriaTile
              label="EXIF metadata"
              value={report.metadata.available ? "Available" : "Missing"}
              sub={
                report.metadata.available
                  ? "Checked against claim"
                  : "Neutral — not proof of fakery"
              }
            />
            <CriteriaTile
              label="Discrepancies"
              value={String(report.discrepancies.length)}
              sub={
                highestSeverity
                  ? `Highest severity: ${highestSeverity}`
                  : "None detected"
              }
            />
          </dl>

          <details className="obsidian-well rounded-2xl px-4 py-3 text-xs text-[var(--text-secondary)]">
            <summary className="cursor-pointer font-semibold text-[var(--text-primary)]">
              How verdicts and scoring rules are applied (in order)
            </summary>
            <ol className="mt-2.5 list-decimal space-y-1 pl-5 text-[11px] leading-relaxed text-[var(--text-muted)]">
              <li>
                <strong className="text-[var(--text-primary)]">MISLEADING:</strong>{" "}
                reliable fetched evidence or a dated earlier appearance shows
                this image is from a different time, place, or context than
                claimed.
              </li>
              <li>
                <strong className="text-[var(--text-primary)]">
                  INSUFFICIENT_EVIDENCE (conflict):
                </strong>{" "}
                reliable evidence exists on both supporting and contradicting
                sides.
              </li>
              <li>
                <strong className="text-[var(--text-primary)]">FALSE:</strong>{" "}
                2+ independent reliable sources with fetched content contradict
                the central claim.
              </li>
              <li>
                <strong className="text-[var(--text-primary)]">TRUE:</strong>{" "}
                2+ independent reliable sources support the claim, nothing about
                the image is inconsistent, and the image is tied to the event.
              </li>
              <li>
                <strong className="text-[var(--text-primary)]">
                  Otherwise INSUFFICIENT_EVIDENCE.
                </strong>{" "}
                EXIF mismatch alone lowers trust and is reported, but never
                decides a verdict.
              </li>
            </ol>
          </details>
        </Card>
      )}

      {report.status === "COMPLETED" && report.discrepancies.length > 0 && (
        <Card className="p-6 space-y-3">
          <div className="flex items-center gap-2">
            <ShieldAlert
              className="h-4.5 w-4.5 text-[#fbbf24]"
              aria-hidden="true"
            />
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Discrepancies detected ({report.discrepancies.length})
            </h2>
          </div>
          <ul className="grid gap-3 md:grid-cols-2">
            {report.discrepancies.map((d, idx) => (
              <li
                key={idx}
                className="obsidian-well rounded-2xl p-4 text-xs space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2 font-semibold">
                  <span className="text-[var(--text-primary)]">{d.type}</span>
                  <span className="rounded-full bg-[var(--brand-tint)] px-2.5 py-0.5 text-[10px] text-[var(--brand)]">
                    Severity: {d.severity}
                  </span>
                </div>
                <p className="text-[var(--text-secondary)]">{d.detail}</p>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {report.status === "COMPLETED" && (
        <>
          <Card className="p-6 space-y-4">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Findings
            </h2>
            <dl className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
              {(
                [
                  ["visual", "Visual"],
                  ["metadata", "Metadata"],
                  ["temporal", "Temporal"],
                  ["geographical", "Geographical"],
                  ["contextual", "Contextual"],
                ] as const
              ).map(([key, label]) => (
                <div
                  key={key}
                  className="obsidian-well rounded-2xl p-4 space-y-2"
                >
                  <dt className="flex flex-wrap items-center justify-between gap-1.5 text-xs font-semibold text-[var(--text-primary)]">
                    <span>{label}</span>
                    <FindingStatusPill status={report.findings[key].status} />
                  </dt>
                  <dd className="text-xs leading-relaxed text-[var(--text-secondary)]">
                    {report.findings[key].detail}
                  </dd>
                </div>
              ))}
            </dl>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card className="p-6 space-y-3">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Metadata (EXIF)
              </h2>
              {!report.metadata.available ? (
                <p className="obsidian-well rounded-2xl p-3.5 text-sm text-[var(--text-secondary)]">
                  No metadata available. This alone says nothing about
                  authenticity.
                </p>
              ) : (
                <dl className="divide-y divide-[var(--border-subtle)] obsidian-well rounded-2xl text-xs">
                  {Object.entries(report.metadata.fields).map(([k, v]) => (
                    <div
                      key={k}
                      className="flex justify-between gap-3 px-3.5 py-2.5"
                    >
                      <dt className="font-mono text-[var(--text-muted)]">{k}</dt>
                      <dd className="text-right text-[var(--text-primary)] break-all">
                        {typeof v === "object" && v !== null
                          ? JSON.stringify(v)
                          : String(v)}
                      </dd>
                    </div>
                  ))}
                </dl>
              )}
            </Card>

            <Card className="p-6 space-y-3 text-sm">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Visual observations
              </h2>
              <p className="text-xs text-[var(--text-muted)]">
                Model observations only — not forensic proof.
              </p>
              <dl className="space-y-2.5 text-xs">
                <div>
                  <dt className="font-semibold text-[var(--text-muted)]">
                    Scene
                  </dt>
                  <dd className="mt-0.5 text-[var(--text-primary)]">
                    {report.vision.scene || "Not available."}
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold text-[var(--text-muted)]">
                    Objects
                  </dt>
                  <dd className="mt-0.5 text-[var(--text-primary)]">
                    {report.vision.objects.length > 0
                      ? report.vision.objects.join(", ")
                      : "None reported."}
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold text-[var(--text-muted)]">
                    Landmarks
                  </dt>
                  <dd className="mt-0.5 text-[var(--text-primary)]">
                    {report.vision.landmarks.length > 0
                      ? report.vision.landmarks.join(", ")
                      : "None recognized."}
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold text-[var(--text-muted)]">
                    OCR text
                  </dt>
                  <dd className="obsidian-well mt-1 whitespace-pre-wrap rounded-xl p-2.5 font-mono text-[var(--text-primary)]">
                    {report.vision.ocr_text || "No readable text detected."}
                  </dd>
                </div>
                <div>
                  <dt className="font-semibold text-[var(--text-muted)]">
                    Earlier appearances
                  </dt>
                  <dd className="mt-1 space-y-1">
                    {report.vision.earlier_appearances.length === 0 ? (
                      <span className="text-[var(--text-muted)]">
                        None recorded.
                      </span>
                    ) : (
                      report.vision.earlier_appearances.map((a, idx) => (
                        <div key={idx}>
                          {isSafeHttpUrl(a.url) ? (
                            <a
                              href={a.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="text-[var(--brand)] hover:underline break-all"
                            >
                              {a.title}
                            </a>
                          ) : (
                            <span>{a.title}</span>
                          )}
                          {a.date ? ` (${a.date})` : ""}
                        </div>
                      ))
                    )}
                  </dd>
                </div>
              </dl>
            </Card>
          </div>

          <Card className="p-6 space-y-3">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Extracted claims
            </h2>
            {report.claims.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                No claims extracted.
              </p>
            ) : (
              <ul className="space-y-2.5">
                {report.claims.map((claim, idx) => (
                  <li
                    key={idx}
                    className="obsidian-well rounded-2xl p-4 text-xs space-y-1"
                  >
                    <p className="text-sm font-medium text-[var(--text-primary)]">
                      {claim.text}
                    </p>
                    <p className="text-[var(--text-muted)]">
                      Location: {claim.location || "—"} · Date:{" "}
                      {claim.resolved_date || claim.date_text || "—"}
                    </p>
                    {claim.entities.length > 0 && (
                      <p className="text-[var(--text-secondary)]">
                        Entities: {claim.entities.join(", ")}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card className="p-6 space-y-5">
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Evidence sources
            </h2>
            <EvidenceList
              title="Supporting evidence"
              items={report.supporting_evidence}
            />
            <EvidenceList
              title="Contradicting evidence"
              items={report.contradicting_evidence}
            />
            <EvidenceList title="Other evidence" items={report.other_evidence} />
          </Card>

          {report.limitations.length > 0 && (
            <Card className="p-6 space-y-2">
              <h2 className="text-base font-semibold text-[var(--text-primary)]">
                Limitations
              </h2>
              <ul className="list-disc pl-5 text-xs text-[var(--text-secondary)] space-y-1">
                {report.limitations.map((lim, idx) => (
                  <li key={idx}>{lim}</li>
                ))}
              </ul>
            </Card>
          )}
        </>
      )}
    </div>
  );
}

function CriteriaTile({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub: string;
}) {
  return (
    <div className="obsidian-well rounded-2xl p-3.5 space-y-1">
      <dt className="text-[11px] font-medium text-[var(--text-muted)]">
        {label}
      </dt>
      <dd className="text-base font-bold text-[var(--text-primary)]">
        {value}
      </dd>
      <p className="text-[11px] leading-snug text-[var(--text-muted)]">{sub}</p>
    </div>
  );
}
