import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileSearch,
  Globe,
  HelpCircle,
  Image as ImageIcon,
  Scale,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { Card } from "../components/ui/Card";

const steps = [
  {
    number: "01",
    icon: ImageIcon,
    wellClass: "obsidian-icon-well-lavender",
    tag: "Metadata",
    title: "Inspect the image",
    detail:
      "Decode safely with Pillow, extract EXIF before re-encoding, and examine visual context and readable text.",
  },
  {
    number: "02",
    icon: FileSearch,
    wellClass: "obsidian-icon-well-cyan",
    tag: "Claims",
    title: "Extract factual claims",
    detail:
      "Identify people, organizations, locations, and relative dates from the caption using structured language analysis.",
  },
  {
    number: "03",
    icon: Globe,
    wellClass: "obsidian-icon-well-lavender",
    tag: "Retrieval",
    title: "Cross-check evidence",
    detail:
      "Run neutral web searches, fetch permitted source pages safely, and require exact quoted passages for stance.",
  },
  {
    number: "04",
    icon: Scale,
    wellClass: "obsidian-icon-well-cyan",
    tag: "Engine",
    title: "Deterministic verdict",
    detail:
      "Apply transparent rule-based logic across independent reliable sources rather than letting a model guess.",
  },
];

const features = [
  {
    icon: ShieldCheck,
    wellClass: "obsidian-icon-well-lavender",
    title: "No fabricated confidence",
    detail:
      "When evidence is missing or providers are unconfigured, VeritasAI reports INSUFFICIENT_EVIDENCE instead of inventing findings.",
  },
  {
    icon: ImageIcon,
    wellClass: "obsidian-icon-well-cyan",
    title: "Neutral on missing EXIF",
    detail:
      "Messaging apps strip metadata routinely. Missing EXIF is recorded as unknown, never treated as proof of manipulation.",
  },
  {
    icon: Scale,
    wellClass: "obsidian-icon-well-lavender",
    title: "Event vs. image distinction",
    detail:
      "Confirming an event happened does not prove a specific photograph depicts it. Discrepancies are surfaced separately.",
  },
];

const verdicts = [
  {
    icon: CheckCircle2,
    label: "True",
    dot: "bg-[#4ade80]",
    text: "Independent reliable sources align and tie the image to the event.",
  },
  {
    icon: AlertTriangle,
    label: "Misleading",
    dot: "bg-[#fbbf24]",
    text: "Image comes from a different time, place, or context than claimed.",
  },
  {
    icon: XCircle,
    label: "False",
    dot: "bg-[#f87171]",
    text: "Two or more independent reliable sources contradict the claim.",
  },
  {
    icon: HelpCircle,
    label: "Insufficient Evidence",
    dot: "bg-[var(--brand)]",
    text: "Not enough reliable fetched evidence—or credible sources conflict.",
  },
];

export function LandingPage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12 space-y-12">
      <div className="space-y-2">
        <div className="flex items-center gap-2.5 text-xs font-semibold uppercase tracking-[0.22em] text-[var(--text-muted)]">
          <span className="h-0.5 w-6 rounded-full bg-[var(--brand)]" />
          <span>Veritas AI</span>
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-[var(--text-primary)] sm:text-5xl">
          Verify What You See.{" "}
          <span className="text-[var(--brand)]">Trust What You Share.</span>
        </h1>
        <p className="max-w-2xl text-base text-[var(--text-muted)]">
          Calm, evidence-backed verification for images and captions.
        </p>
      </div>

      {/* Signature Obsidian Dial Focal Panel */}
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35 }}
      >
        <Card tint="blue" className="p-6 sm:p-10">
          <div className="grid gap-8 lg:grid-cols-12 lg:items-center">
            {/* Left info + CTAs */}
            <div className="space-y-6 lg:col-span-5">
              <div className="space-y-2">
                <div className="inline-flex items-center gap-2 text-xs font-medium text-[var(--accent-cyan)]">
                  <span className="h-2 w-2 rounded-full bg-[#38bdf8] shadow-[0_0_12px_rgba(56,189,248,0.85)]" />
                  <span>Multi-stage verification pipeline</span>
                </div>
                <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
                  Submit an image with its caption to check metadata, visual
                  context, structured claims, and fetched web evidence side by
                  side.
                </p>
              </div>

              <div className="flex flex-wrap gap-3">
                <Link
                  to="/verify"
                  className="obsidian-pill-btn inline-flex items-center justify-center gap-2 rounded-full px-6 py-3 text-sm font-semibold transition-all"
                >
                  <span>Verify an image</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  to="/register"
                  className="obsidian-well inline-flex items-center justify-center rounded-full px-5 py-3 text-sm font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--border-strong)]"
                >
                  Create account
                </Link>
              </div>
            </div>

            {/* Center Obsidian Verification Dial (no fake metrics) */}
            <div className="flex justify-center lg:col-span-3">
              <div className="obsidian-well relative flex h-52 w-52 items-center justify-center rounded-full p-4">
                <svg
                  className="absolute inset-0 h-full w-full -rotate-90"
                  viewBox="0 0 200 200"
                  aria-hidden="true"
                >
                  <defs>
                    <linearGradient
                      id="obsidian-arc"
                      x1="0%"
                      y1="0%"
                      x2="100%"
                      y2="100%"
                    >
                      <stop offset="0%" stopColor="#38bdf8" />
                      <stop offset="48%" stopColor="#3b82f6" />
                      <stop offset="80%" stopColor="#a855f7" />
                      <stop offset="100%" stopColor="#fb923c" />
                    </linearGradient>
                    <filter id="landing-glow" x="-30%" y="-30%" width="160%" height="160%">
                      <feGaussianBlur stdDeviation="4" result="blur" />
                      <feMerge>
                        <feMergeNode in="blur" />
                        <feMergeNode in="SourceGraphic" />
                      </feMerge>
                    </filter>
                  </defs>
                  <circle
                    cx="100"
                    cy="100"
                    r="86"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeDasharray="2 7"
                    className="text-[var(--text-muted)] opacity-35"
                  />
                  <circle
                    cx="100"
                    cy="100"
                    r="76"
                    fill="none"
                    stroke="url(#obsidian-arc)"
                    strokeWidth="6.5"
                    strokeLinecap="round"
                    strokeDasharray="240 478"
                    filter="url(#landing-glow)"
                  />
                </svg>
                <div className="obsidian-card relative flex h-32 w-32 flex-col items-center justify-center gap-1.5 rounded-full text-center">
                  <ShieldCheck
                    className="h-8 w-8 text-[var(--accent-cyan)]"
                    aria-hidden="true"
                  />
                  <span className="text-[11px] font-semibold uppercase tracking-widest text-[var(--text-primary)]">
                    VeritasAI
                  </span>
                </div>
              </div>
            </div>

            {/* Right verdict guide (exact 4 honest outcomes) */}
            <div className="space-y-2.5 lg:col-span-4">
              {verdicts.map(({ icon: Icon, label, dot, text }) => (
                <div
                  key={label}
                  className="obsidian-well flex items-start gap-3 rounded-2xl px-3.5 py-2.5"
                >
                  <span
                    className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${dot}`}
                    aria-hidden="true"
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5">
                      <Icon
                        className="h-3.5 w-3.5 text-[var(--text-secondary)]"
                        aria-hidden="true"
                      />
                      <span className="text-xs font-semibold text-[var(--text-primary)]">
                        {label}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[11px] leading-snug text-[var(--text-muted)]">
                      {text}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </Card>
      </motion.section>

      {/* Tactile 2x2 / 4-card How It Works */}
      <section aria-labelledby="how-it-works-heading" className="space-y-5">
        <div className="space-y-1">
          <h2
            id="how-it-works-heading"
            className="text-xl font-semibold tracking-tight text-[var(--text-primary)]"
          >
            How it works
          </h2>
          <p className="text-sm text-[var(--text-muted)]">
            Every verification runs through four auditable stages.
          </p>
        </div>
        <div className="grid gap-5 sm:grid-cols-2">
          {steps.map(({ number, icon: Icon, wellClass, tag, title, detail }) => (
            <Card key={title} className="p-6 space-y-4">
              <div className="flex items-center justify-between gap-3">
                <span
                  className={`${wellClass} inline-flex h-12 w-12 items-center justify-center rounded-full`}
                >
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <span className="obsidian-well rounded-full px-3 py-1 font-mono text-[11px] font-medium text-[var(--text-muted)]">
                  {number} · {tag}
                </span>
              </div>
              <div className="space-y-1.5">
                <h3 className="text-base font-semibold text-[var(--text-primary)]">
                  {title}
                </h3>
                <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
                  {detail}
                </p>
              </div>
            </Card>
          ))}
        </div>
      </section>

      {/* Investigative Honesty Principles */}
      <section aria-labelledby="principles-heading" className="space-y-5 pb-4">
        <div className="space-y-1">
          <h2
            id="principles-heading"
            className="text-xl font-semibold tracking-tight text-[var(--text-primary)]"
          >
            Built for investigative honesty
          </h2>
          <p className="text-sm text-[var(--text-muted)]">
            Clear boundaries between evidence, model observations, and system
            limitations.
          </p>
        </div>
        <div className="grid gap-5 md:grid-cols-3">
          {features.map(({ icon: Icon, wellClass, title, detail }) => (
            <Card key={title} className="p-6 space-y-3.5">
              <span
                className={`${wellClass} inline-flex h-11 w-11 items-center justify-center rounded-full`}
              >
                <Icon className="h-5 w-5" aria-hidden="true" />
              </span>
              <div className="space-y-1.5">
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  {title}
                </h3>
                <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
                  {detail}
                </p>
              </div>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
