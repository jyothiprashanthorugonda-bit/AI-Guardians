import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Check,
  Clock,
  History,
  MessageSquare,
  Moon,
  Plus,
  SearchCheck,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";
import { api, ApiClientError } from "../lib/api";
import type { DashboardStats, HealthResponse } from "../types/api";
import { useAuth } from "../contexts/AuthContext";
import { useTheme } from "../contexts/ThemeContext";
import { DashboardChat } from "../components/DashboardChat";
import { VerdictBadge } from "../components/VerdictBadge";
import { Alert } from "../components/ui/Alert";
import { Card, Spinner } from "../components/ui/Card";

function getGreeting(hour: number): string {
  if (hour < 12) return "Good Morning,";
  if (hour < 17) return "Good Afternoon,";
  return "Good Evening,";
}

function buildSparklinePoints(values: number[], width: number, height: number) {
  const padX = 14;
  const padY = 12;
  const usableW = width - padX * 2;
  const usableH = height - padY * 2;
  const maxVal = Math.max(...values, 1);
  const allZero = values.every((v) => v === 0);

  return values.map((v, i) => {
    const x =
      values.length <= 1 ? width / 2 : padX + (i / (values.length - 1)) * usableW;
    // Calm ambient horizontal wave when there are zero reports yet (no fake spikes/labels)
    const y = allZero
      ? height - 16 - Math.sin((i / Math.max(values.length - 1, 1)) * Math.PI * 2) * 8
      : padY + usableH - (v / maxVal) * usableH * 0.78;
    return { x, y, v };
  });
}

function pointsToSmoothPath(pts: Array<{ x: number; y: number }>): string {
  if (pts.length === 0) return "";
  if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
  let d = `M ${pts[0].x.toFixed(1)} ${pts[0].y.toFixed(1)}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i];
    const p1 = pts[i + 1];
    const mx = ((p0.x + p1.x) / 2).toFixed(1);
    d += ` C ${mx} ${p0.y.toFixed(1)}, ${mx} ${p1.y.toFixed(1)}, ${p1.x.toFixed(1)} ${p1.y.toFixed(1)}`;
  }
  return d;
}

export function DashboardPage() {
  const { user } = useAuth();
  const { resolved, toggleTheme } = useTheme();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const interval = window.setInterval(() => setNow(new Date()), 30_000);
    return () => window.clearInterval(interval);
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([api.health(), api.dashboardStats()])
      .then(([healthData, statsData]) => {
        if (!active) return;
        setHealth(healthData);
        setStats(statsData);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Could not load dashboard data.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const allUnconfigured =
    health &&
    health.providers.llm === "not_configured" &&
    health.providers.search === "not_configured";

  const providerConfiguredCount = health
    ? [
        health.providers.llm === "configured",
        health.providers.search === "configured",
        health.providers.reverse_image === "configured",
      ].filter(Boolean).length
    : 0;

  const totalHealthChecks = 4;
  const okHealthChecks = health
    ? [
        health.database === "ok",
        health.providers.llm === "configured",
        health.providers.search === "configured",
        health.providers.reverse_image === "configured",
      ].filter(Boolean).length
    : 0;
  const systemHealthPct = Math.round((okHealthChecks / totalHealthChecks) * 100);

  const decisiveCount = stats
    ? (stats.by_verdict.TRUE ?? 0) +
      (stats.by_verdict.MISLEADING ?? 0) +
      (stats.by_verdict.FALSE ?? 0)
    : 0;
  const decisivePct =
    stats && stats.total > 0 ? Math.round((decisiveCount / stats.total) * 100) : 0;

  // Last 7 days real activity bars
  const weeklyBars = useMemo(() => {
    const raw = stats?.daily_counts ?? [];
    if (raw.length >= 7) return raw.slice(-7);
    const out: Array<{ date: string; count: number }> = [];
    for (let i = 6; i >= 0; i--) {
      const d = new Date(now);
      d.setDate(d.getDate() - i);
      const iso = d.toISOString().slice(0, 10);
      const found = raw.find((r) => r.date === iso);
      out.push({ date: iso, count: found?.count ?? 0 });
    }
    return out;
  }, [stats, now]);

  const peakCount = Math.max(...weeklyBars.map((b) => b.count), 0);
  const sparkPoints = useMemo(() => {
    const vals = weeklyBars.map((b) => b.count);
    return buildSparklinePoints(vals, 420, 66);
  }, [weeklyBars]);
  const sparkPath = useMemo(() => pointsToSmoothPath(sparkPoints), [sparkPoints]);

  const timeString = now.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
  const dateString = now.toLocaleDateString([], {
    month: "long",
    day: "numeric",
    year: "numeric",
  });
  const weekdayString = now.toLocaleDateString([], { weekday: "long" });

  const latestReportId = stats?.recent?.[0]?.id;
  const modeLabel = allUnconfigured
    ? "Development"
    : providerConfiguredCount === 3
      ? "Full Live"
      : "Live Ready";

  const scrollToAssistant = () => {
    const el = document.getElementById("dashboard-assistant");
    if (el && typeof el.scrollIntoView === "function") {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <div className="mx-auto max-w-[1160px] px-4 py-5 sm:px-6 space-y-5">
      {allUnconfigured && (
        <Alert variant="warning" title="Development mode">
          Development mode: no external AI or search providers are configured in{" "}
          <code className="font-mono text-xs">backend/.env</code>. Real
          verification requires configured keys.
        </Alert>
      )}

      {loading && <Spinner label="Loading dashboard..." />}
      {error && <Alert variant="error">{error}</Alert>}

      {!loading && (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* ROW 1 LEFT: Greeting Hero Card with glowing electric-blue wave */}
          <Card className="p-6 lg:col-span-8 flex flex-col justify-between gap-4 overflow-hidden relative">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-1">
                <p className="text-sm font-medium text-[var(--text-secondary)]">
                  {getGreeting(now.getHours())}
                </p>
                <h1 className="text-3xl font-bold tracking-tight text-[var(--text-primary)]">
                  {user?.name}
                </h1>
                <p className="text-xs text-[var(--text-muted)] max-w-sm pt-1">
                  Verify images and captions with calm, evidence-backed checks.
                </p>
              </div>
              <span className="obsidian-well inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 font-mono text-xs font-medium text-[var(--text-primary)]">
                <Clock className="h-3.5 w-3.5 text-[var(--brand)]" aria-hidden="true" />
                {timeString}
              </span>
            </div>

            {/* Glowing electric-blue SVG sparkline */}
            <div className="w-full pt-1" aria-hidden="true">
              <svg
                viewBox="0 0 420 66"
                className="h-16 w-full overflow-visible"
                preserveAspectRatio="none"
              >
                <defs>
                  <linearGradient id="hero-wave-stroke" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#1d4ed8" stopOpacity="0.25" />
                    <stop offset="45%" stopColor="#3b82f6" stopOpacity="0.95" />
                    <stop offset="85%" stopColor="#93c5fd" stopOpacity="1" />
                    <stop offset="100%" stopColor="#60a5fa" stopOpacity="0.2" />
                  </linearGradient>
                  <filter id="hero-wave-glow" x="-20%" y="-80%" width="140%" height="260%">
                    <feGaussianBlur stdDeviation="4" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>
                <path
                  d={sparkPath}
                  fill="none"
                  stroke="url(#hero-wave-stroke)"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  filter="url(#hero-wave-glow)"
                />
                {sparkPoints.map((pt, i) => (
                  <circle
                    key={i}
                    cx={pt.x}
                    cy={pt.y}
                    r={pt.v > 0 && pt.v === peakCount ? 4 : 2.2}
                    fill={pt.v > 0 && pt.v === peakCount ? "#e0f2fe" : "#60a5fa"}
                    filter="url(#hero-wave-glow)"
                  />
                ))}
              </svg>
            </div>
          </Card>

          {/* ROW 1 RIGHT: Blue Glass Date & Provider Overview Card */}
          <Card tint="blue" className="p-6 lg:col-span-4 flex flex-col justify-between gap-4">
            <div className="space-y-0.5">
              <p className="text-sm font-semibold text-[var(--text-primary)]">
                {dateString}
              </p>
              <p className="text-xs text-[var(--text-muted)]">{weekdayString}</p>
            </div>

            <div className="flex items-center gap-4">
              <span className="obsidian-icon-well-cyan flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl">
                <ShieldCheck className="h-6 w-6" aria-hidden="true" />
              </span>
              <div>
                <p className="text-3xl font-bold tracking-tight text-[var(--text-primary)] leading-none">
                  {providerConfiguredCount}
                  <span className="text-lg font-medium text-[var(--text-muted)]">/3</span>
                </p>
                <p className="mt-1 text-xs text-[var(--text-secondary)]">
                  Providers configured
                </p>
              </div>
            </div>

            <div className="flex items-center justify-between text-[11px] text-[var(--text-muted)] pt-1 border-t border-[var(--border-subtle)]">
              <span>LLM: {health?.providers.llm === "configured" ? "Ready" : "Off"}</span>
              <span>Search: {health?.providers.search === "configured" ? "Ready" : "Off"}</span>
            </div>
          </Card>

          {/* ROW 2 LEFT: Verification Breakdown Ring Card ("Productivity" card in reference) */}
          <Card className="p-6 lg:col-span-8 flex flex-col justify-between gap-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Verification Overview
              </h2>
              <Link
                to="/history"
                className="text-xs font-medium text-[var(--brand)] hover:underline"
              >
                All reports
              </Link>
            </div>

            <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
              <div className="space-y-4">
                <div>
                  <p className="text-4xl font-bold tracking-tight text-[var(--text-primary)]">
                    {stats?.total ?? 0}
                    <span className="ml-1.5 text-base font-medium text-[var(--text-muted)]">
                      reports
                    </span>
                  </p>
                  <p className="text-xs text-[var(--text-muted)] mt-1">
                    {stats && stats.total > 0
                      ? `${decisivePct}% reached a decisive verdict`
                      : "Start by verifying your first image"}
                  </p>
                </div>

                <dl className="grid grid-cols-3 sm:grid-cols-5 gap-x-5 gap-y-2.5 text-xs">
                  <MiniMetric label="True" value={stats?.by_verdict.TRUE ?? 0} dot="bg-[#4ade80]" />
                  <MiniMetric
                    label="Misleading"
                    value={stats?.by_verdict.MISLEADING ?? 0}
                    dot="bg-[#fb923c]"
                  />
                  <MiniMetric label="False" value={stats?.by_verdict.FALSE ?? 0} dot="bg-[#fb7185]" />
                  <MiniMetric
                    label="Insufficient"
                    value={stats?.by_verdict.INSUFFICIENT_EVIDENCE ?? 0}
                    dot="bg-[#60a5fa]"
                  />
                  <MiniMetric label="Failed" value={stats?.failed ?? 0} dot="bg-[#f87171]" />
                </dl>
              </div>

              {/* Glowing Blue-to-Cyan-to-Purple SVG Ring */}
              <div className="shrink-0 flex justify-center">
                <GradientRing
                  id="overview-ring"
                  pct={stats && stats.total > 0 ? decisivePct : 0}
                  colorStops={["#38bdf8", "#3b82f6", "#7c3aed", "#a855f7"]}
                  size={128}
                  strokeWidth={8}
                  label={stats && stats.total > 0 ? `${decisivePct}%` : "0"}
                  sublabel={stats && stats.total > 0 ? "Decisive" : "Reports"}
                />
              </div>
            </div>
          </Card>

          {/* ROW 2 RIGHT: Warm Amber Glow Action Ring Card ("Focus Timer" card in reference) */}
          <Card tint="amber" className="p-6 lg:col-span-4 flex flex-col items-center justify-between gap-4 text-center">
            <h2 className="self-start text-sm font-semibold text-[var(--text-primary)]">
              Quick Verify
            </h2>

            <GradientRing
              id="verify-amber-ring"
              pct={Math.round((providerConfiguredCount / 3) * 100)}
              colorStops={["#fde68a", "#fb923c", "#ea580c", "#9a3412"]}
              size={124}
              strokeWidth={7}
              label={`${providerConfiguredCount}/3`}
              sublabel="Ready"
            />

            <Link
              to="/verify"
              className="obsidian-pill-btn inline-flex items-center justify-center gap-2 rounded-full px-6 py-2 text-sm font-semibold transition-all w-full max-w-[190px]"
            >
              <SearchCheck className="h-4 w-4" aria-hidden="true" />
              <span>Verify an image</span>
            </Link>
          </Card>

          {/* ROW 3 LEFT: Recent Reports Checklist Card ("Tasks" card in reference) */}
          <Card className="p-6 lg:col-span-7 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Recent Reports
              </h2>
              <Link
                to="/verify"
                title="New verification"
                aria-label="New verification"
                className="obsidian-well inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>

            {!stats || stats.total === 0 ? (
              <div className="obsidian-well rounded-2xl p-8 text-center space-y-1.5">
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  No verification reports yet
                </h3>
                <p className="text-xs text-[var(--text-muted)]">
                  Submit your first image and caption to see verdict
                  distributions and recent reports here.
                </p>
              </div>
            ) : (
              <ul className="space-y-2.5">
                {stats.recent.slice(0, 4).map((report) => {
                  const isFailed = report.status === "FAILED";
                  const isDone = report.status === "COMPLETED";
                  return (
                    <li
                      key={report.id}
                      className="flex items-center justify-between gap-3 rounded-xl px-2 py-2 transition-colors hover:bg-[var(--bg-surface-muted)]/60"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <span
                          className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border ${
                            isFailed
                              ? "border-[#fb7185]/60 bg-[#fb7185]/20 text-[#fda4af]"
                              : isDone
                                ? "border-[#60a5fa]/60 bg-gradient-to-br from-[#3b82f6] to-[#2563eb] text-white shadow-[0_0_12px_rgba(59,130,246,0.5)]"
                                : "border-[var(--border-subtle)] text-[var(--text-muted)]"
                          }`}
                          aria-hidden="true"
                        >
                          {isFailed ? (
                            <AlertCircle className="h-3.5 w-3.5" />
                          ) : (
                            <Check className="h-3.5 w-3.5" />
                          )}
                        </span>
                        <div className="min-w-0">
                          <Link
                            to={`/reports/${encodeURIComponent(report.id)}`}
                            className="block truncate text-sm font-medium text-[var(--text-primary)] hover:text-[var(--brand)]"
                          >
                            {report.caption}
                          </Link>
                          <p className="text-[11px] text-[var(--text-muted)]">
                            {new Date(report.created_at).toLocaleString()}
                          </p>
                        </div>
                      </div>
                      <div className="shrink-0">
                        {isFailed ? (
                          <span className="text-xs font-medium text-[#fda4af]">
                            Failed
                          </span>
                        ) : report.verdict ? (
                          <VerdictBadge verdict={report.verdict} size="sm" />
                        ) : (
                          <span className="text-xs text-[#fdba74]">
                            {report.status}
                          </span>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>

          {/* ROW 3 RIGHT: Glowing Mood-Style Verification Mode Wave Card */}
          <Card tint="amber" className="p-6 lg:col-span-5 flex flex-col justify-between gap-4">
            <div className="space-y-1">
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Verification Mode
              </h2>
              <p className="text-lg font-semibold text-[#60a5fa]">{modeLabel}</p>
            </div>

            <div className="w-full" aria-hidden="true">
              <svg viewBox="0 0 320 68" className="h-16 w-full overflow-visible">
                <defs>
                  <linearGradient id="mood-wave" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#3b82f6" stopOpacity="0.25" />
                    <stop offset="35%" stopColor="#60a5fa" stopOpacity="1" />
                    <stop offset="72%" stopColor="#c4b5fd" stopOpacity="0.95" />
                    <stop offset="100%" stopColor="#fb923c" stopOpacity="0.85" />
                  </linearGradient>
                  <filter id="mood-glow" x="-10%" y="-60%" width="120%" height="220%">
                    <feGaussianBlur stdDeviation="4.5" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>
                <path
                  d="M 0 36 C 55 56, 95 16, 155 34 C 215 52, 260 44, 320 14"
                  fill="none"
                  stroke="url(#mood-wave)"
                  strokeWidth="3"
                  strokeLinecap="round"
                  filter="url(#mood-glow)"
                />
              </svg>
            </div>

            <div className="space-y-0.5 text-xs">
              <p className="text-[var(--text-muted)]">External Search</p>
              <p
                className={`font-semibold ${
                  health?.providers.search === "configured"
                    ? "text-[#4ade80]"
                    : "text-[#fb923c]"
                }`}
              >
                {health?.providers.search === "configured"
                  ? "Ready"
                  : "Not configured"}
              </p>
            </div>
          </Card>

          {/* ROW 4 LEFT: Glowing Vertical Capsule Activity Bars ("Weekly Activity") */}
          <Card className="p-6 lg:col-span-7 flex flex-col justify-between gap-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                Weekly Activity
              </h2>
              <span className="text-xs text-[var(--text-muted)]">Last 7 Days</span>
            </div>

            <div className="flex items-end justify-between gap-3 h-40 pt-6 pb-1 px-1">
              {weeklyBars.map((bar) => {
                const pct = peakCount > 0 ? Math.max((bar.count / peakCount) * 100, bar.count > 0 ? 18 : 0) : 0;
                const isPeak = peakCount > 0 && bar.count === peakCount;
                const dayLabel = new Date(`${bar.date}T12:00:00Z`).toLocaleDateString(
                  [],
                  { weekday: "short" },
                );
                return (
                  <div
                    key={bar.date}
                    className="flex flex-1 flex-col items-center gap-2.5 h-full justify-end"
                  >
                    <div className="relative flex w-full max-w-[14px] flex-1 items-end rounded-full bg-white/[0.06] overflow-visible">
                      {isPeak && (
                        <span className="absolute -top-7 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-lg border border-white/15 bg-[#0f172a]/90 px-2 py-0.5 text-[10px] font-semibold text-white shadow-lg">
                          {bar.count}
                        </span>
                      )}
                      {bar.count > 0 && (
                        <div
                          className="activity-capsule-fill w-full rounded-full transition-all duration-300"
                          style={{ height: `${pct}%` }}
                          title={`${bar.date}: ${bar.count} report(s)`}
                        />
                      )}
                    </div>
                    <span
                      className={`text-[11px] font-medium ${
                        isPeak ? "text-[var(--text-primary)]" : "text-[var(--text-muted)]"
                      }`}
                    >
                      {dayLabel}
                    </span>
                  </div>
                );
              })}
            </div>
          </Card>

          {/* ROW 4 RIGHT: 3x2 Shortcuts Frosted Mini-Tile Grid ("Shortcuts") */}
          <Card tint="violet" className="p-6 lg:col-span-5 space-y-4">
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Shortcuts
            </h2>
            <div className="grid grid-cols-3 gap-3">
              <ShortcutTile to="/verify" icon={SearchCheck} label="Verify" />
              <ShortcutTile to="/history" icon={History} label="History" />
              <ShortcutTile
                to={latestReportId ? `/reports/${encodeURIComponent(latestReportId)}` : "/history"}
                icon={Sparkles}
                label="Latest"
              />
              <button
                type="button"
                onClick={scrollToAssistant}
                className="obsidian-well flex flex-col items-center justify-center gap-2 rounded-2xl py-4 px-2 text-xs font-medium text-[var(--text-secondary)] transition-all hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                <MessageSquare className="h-5 w-5 text-[var(--text-primary)]" aria-hidden="true" />
                <span>Assistant</span>
              </button>
              <ShortcutTile to="/settings" icon={Settings} label="Settings" />
              <button
                type="button"
                onClick={toggleTheme}
                className="obsidian-well flex flex-col items-center justify-center gap-2 rounded-2xl py-4 px-2 text-xs font-medium text-[var(--text-secondary)] transition-all hover:border-[var(--border-strong)] hover:text-[var(--text-primary)] cursor-pointer"
              >
                {resolved === "dark" ? (
                  <Sun className="h-5 w-5 text-[var(--text-primary)]" aria-hidden="true" />
                ) : (
                  <Moon className="h-5 w-5 text-[var(--text-primary)]" aria-hidden="true" />
                )}
                <span>{resolved === "dark" ? "Light" : "Dark"}</span>
              </button>
            </div>
          </Card>

          {/* ROW 5 LEFT: Verification Assistant Chat */}
          <div id="dashboard-assistant" className="lg:col-span-7">
            <DashboardChat />
          </div>

          {/* ROW 5 RIGHT: System Status Ring + Glowing Horizontal Bars */}
          {health && (
            <Card tint="violet" className="p-6 lg:col-span-5 flex flex-col justify-between gap-5">
              <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                System Status
              </h2>

              <div className="flex justify-center">
                <GradientRing
                  id="system-status-ring"
                  pct={systemHealthPct}
                  colorStops={["#38bdf8", "#3b82f6", "#60a5fa", "#818cf8"]}
                  size={122}
                  strokeWidth={7}
                  label={`${systemHealthPct}%`}
                  sublabel={systemHealthPct === 100 ? "Optimal" : "Partial"}
                />
              </div>

              <div className="space-y-3.5 text-xs">
                <StatusBar
                  label="Database"
                  status={health.database === "ok" ? "OK" : "Error"}
                  pct={health.database === "ok" ? 100 : 12}
                  ok={health.database === "ok"}
                />
                <StatusBar
                  label="LLM Provider"
                  status={health.providers.llm === "configured" ? "Ready" : "Off"}
                  pct={health.providers.llm === "configured" ? 100 : 8}
                  ok={health.providers.llm === "configured"}
                />
                <StatusBar
                  label="Web Search"
                  status={health.providers.search === "configured" ? "Ready" : "Off"}
                  pct={health.providers.search === "configured" ? 100 : 8}
                  ok={health.providers.search === "configured"}
                />
                <StatusBar
                  label="Reverse Image"
                  status={
                    health.providers.reverse_image === "configured" ? "Ready" : "Off"
                  }
                  pct={health.providers.reverse_image === "configured" ? 100 : 8}
                  ok={health.providers.reverse_image === "configured"}
                />
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

function GradientRing({
  id,
  pct,
  colorStops,
  size,
  strokeWidth,
  label,
  sublabel,
}: {
  id: string;
  pct: number;
  colorStops: [string, string, string, string];
  size: number;
  strokeWidth: number;
  label: string;
  sublabel: string;
}) {
  const clamped = Math.max(0, Math.min(100, pct));
  const r = (size - strokeWidth * 2 - 8) / 2;
  const cx = size / 2;
  const circ = 2 * Math.PI * r;
  const offset = circ - (clamped / 100) * circ;

  return (
    <div
      className="relative flex items-center justify-center"
      style={{ width: size, height: size }}
    >
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        className="-rotate-90 overflow-visible"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id={id} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor={colorStops[0]} />
            <stop offset="38%" stopColor={colorStops[1]} />
            <stop offset="72%" stopColor={colorStops[2]} />
            <stop offset="100%" stopColor={colorStops[3]} />
          </linearGradient>
          <filter id={`${id}-glow`} x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="3.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        <circle
          cx={cx}
          cy={cx}
          r={r}
          fill="none"
          stroke="rgba(255,255,255,0.09)"
          strokeWidth={strokeWidth}
        />
        {clamped > 0 && (
          <circle
            cx={cx}
            cy={cx}
            r={r}
            fill="none"
            stroke={`url(#${id})`}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circ}
            strokeDashoffset={offset}
            filter={`url(#${id}-glow)`}
          />
        )}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center leading-tight">
        <span className="text-xl font-bold text-[var(--text-primary)]">{label}</span>
        <span className="text-[10px] font-medium text-[var(--text-muted)]">
          {sublabel}
        </span>
      </div>
    </div>
  );
}

function MiniMetric({
  label,
  value,
  dot,
}: {
  label: string;
  value: number;
  dot: string;
}) {
  return (
    <div className="space-y-0.5">
      <dt className="flex items-center gap-1.5 text-[11px] text-[var(--text-muted)]">
        <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden="true" />
        <span>{label}</span>
      </dt>
      <dd className="text-lg font-bold text-[var(--text-primary)]">{value}</dd>
    </div>
  );
}

function ShortcutTile({
  to,
  icon: Icon,
  label,
}: {
  to: string;
  icon: typeof SearchCheck;
  label: string;
}) {
  return (
    <Link
      to={to}
      className="obsidian-well flex flex-col items-center justify-center gap-2 rounded-2xl py-4 px-2 text-xs font-medium text-[var(--text-secondary)] transition-all hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
    >
      <Icon className="h-5 w-5 text-[var(--text-primary)]" aria-hidden="true" />
      <span>{label}</span>
    </Link>
  );
}

function StatusBar({
  label,
  status,
  pct,
  ok,
}: {
  label: string;
  status: string;
  pct: number;
  ok: boolean;
}) {
  return (
    <div className="grid grid-cols-[92px_1fr_44px] items-center gap-3">
      <span className="text-[var(--text-secondary)] truncate">{label}</span>
      <div className="h-1.5 w-full rounded-full bg-white/[0.08] overflow-hidden">
        <div
          className={`h-full rounded-full transition-all ${
            ok ? "status-bar-fill" : "status-bar-fill-amber"
          }`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="text-right font-mono text-[11px] text-[var(--text-primary)]">
        {status}
      </span>
    </div>
  );
}
