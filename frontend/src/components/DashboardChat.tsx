import { useEffect, useRef, useState, type FormEvent } from "react";
import { MessageSquare, Send, Trash2 } from "lucide-react";
import { api, ApiClientError } from "../lib/api";
import type { ChatMessage } from "../types/api";
import { Alert } from "./ui/Alert";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";

const MAX_MESSAGE_LEN = 1000;

const QUICK_PROMPTS = [
  "Why is my latest report insufficient?",
  "Show sources from my latest report",
  "Why did my report fail?",
  "How is the score calculated?",
  "Summarize my reports",
];

export function DashboardChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [mode, setMode] = useState<"LIVE" | "DEVELOPMENT" | "LOCAL" | null>(
    null,
  );
  const [model, setModel] = useState<string | null>(null);
  const [limitations, setLimitations] = useState<string[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === "function") {
      endRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [messages, sending]);

  const sendMessage = async (rawText: string) => {
    setError(null);
    const trimmed = rawText.trim();
    if (!trimmed || sending) return;
    if (trimmed.length > MAX_MESSAGE_LEN) {
      setError(`Message must not exceed ${MAX_MESSAGE_LEN} characters.`);
      return;
    }

    const historyToSend = messages.slice(-10);
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setSending(true);

    try {
      const response = await api.sendChat({
        message: trimmed,
        history: historyToSend,
      });
      setMode(response.mode);
      setModel(response.model);
      setLimitations(response.limitations ?? []);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: response.reply },
      ]);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Could not reach the assistant. Please try again.",
      );
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await sendMessage(input);
  };

  const handleClear = () => {
    setMessages([]);
    setMode(null);
    setModel(null);
    setLimitations([]);
    setError(null);
  };

  return (
    <Card className="p-6 space-y-4 h-full flex flex-col justify-between">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="obsidian-icon-well-cyan inline-flex h-9 w-9 items-center justify-center rounded-xl">
              <MessageSquare className="h-4 w-4" aria-hidden="true" />
            </span>
            <h2 className="text-sm font-semibold text-[var(--text-primary)]">
              Verification Assistant
            </h2>
            {mode === "DEVELOPMENT" && (
              <span className="rounded-full bg-[#fffbeb] px-2.5 py-0.5 text-[11px] font-medium text-[#78350f] dark:bg-[#331a05] dark:text-[#fde68a]">
                Development mode
              </span>
            )}
            {mode === "LOCAL" && (
              <span className="rounded-full bg-[#ecfeff] px-2.5 py-0.5 text-[11px] font-medium text-[#155e75] dark:bg-[#083344] dark:text-[#67e8f9]">
                Local report data
              </span>
            )}
            {mode === "LIVE" && model && (
              <span className="rounded-full bg-[var(--brand-tint)] px-2.5 py-0.5 font-mono text-[11px] text-[var(--brand)]">
                {model}
              </span>
            )}
          </div>
          <p className="text-xs text-[var(--text-muted)]">
            Ask about your reports, sources, failures, EXIF neutrality, or scoring.
            Live AI uses OpenAI or Gemini when configured in{" "}
            <code className="font-mono">backend/.env</code>. Do not share secrets.
          </p>
        </div>

        {messages.length > 0 && (
          <Button variant="ghost" size="sm" onClick={handleClear}>
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Clear</span>
          </Button>
        )}
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {limitations.length > 0 && (
        <Alert variant="warning">
          <ul className="space-y-1">
            {limitations.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </Alert>
      )}

      <div className="flex flex-wrap gap-2" aria-label="Quick prompts">
        {QUICK_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            disabled={sending}
            onClick={() => void sendMessage(prompt)}
            className="obsidian-well rounded-full px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition hover:text-[var(--text-primary)] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {prompt}
          </button>
        ))}
      </div>

      <div
        role="log"
        aria-live="polite"
        aria-label="Assistant conversation"
        className="obsidian-well max-h-72 min-h-[100px] space-y-3 overflow-y-auto rounded-2xl p-4"
      >
        {messages.length === 0 ? (
          <p className="text-xs text-[var(--text-muted)]">
            Example questions: &ldquo;Why did my report say INSUFFICIENT_EVIDENCE?&rdquo;,
            &ldquo;How is the preliminary score calculated?&rdquo;, or
            &ldquo;Summarize my recent verification results.&rdquo;
          </p>
        ) : (
          messages.map((msg, idx) => (
            <div
              key={idx}
              className={`flex ${
                msg.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-sm whitespace-pre-wrap break-words ${
                  msg.role === "user"
                    ? "obsidian-pill-btn font-medium"
                    : "obsidian-card text-[var(--text-primary)]"
                }`}
              >
                <span className="sr-only">
                  {msg.role === "user" ? "You: " : "Assistant: "}
                </span>
                {msg.content}
              </div>
            </div>
          ))
        )}
        {sending && (
          <p className="text-xs text-[var(--text-muted)]">Thinking...</p>
        )}
        <div ref={endRef} />
      </div>

      <form onSubmit={handleSubmit} className="flex flex-col gap-2.5 sm:flex-row">
        <label htmlFor="dashboard-chat-input" className="sr-only">
          Ask the verification assistant
        </label>
        <input
          id="dashboard-chat-input"
          type="text"
          value={input}
          maxLength={MAX_MESSAGE_LEN}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about your reports or verification methodology..."
          className="obsidian-well flex-1 rounded-full px-4 py-2.5 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
        />
        <Button type="submit" loading={sending} disabled={!input.trim()}>
          <Send className="h-4 w-4" aria-hidden="true" />
          <span>Send</span>
        </Button>
      </form>
    </Card>
  );
}
