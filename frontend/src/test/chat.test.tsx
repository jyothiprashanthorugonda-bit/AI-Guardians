import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DashboardChat } from "../components/DashboardChat";

describe("DashboardChat", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("sends message and renders DEVELOPMENT mode reply as plain text", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          reply: "The OpenAI assistant is in development mode. <img src=x onerror=alert(1)>",
          mode: "DEVELOPMENT",
          model: null,
          limitations: ["OpenAI chat provider is not configured."],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    render(<DashboardChat />);
    const user = userEvent.setup();
    await user.type(
      screen.getByLabelText(/ask the verification assistant/i),
      "How does scoring work?",
    );
    await user.click(screen.getByRole("button", { name: /send/i }));

    await waitFor(() => {
      expect(screen.getByText(/^Development mode$/)).toBeInTheDocument();
      expect(
        screen.getByText(/<img src=x onerror=alert\(1\)>/i),
      ).toBeInTheDocument();
    });
  });

  it("supports quick prompts and renders LOCAL fallback badge with limitations", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          reply: "How the preliminary score works: starts at 50.",
          mode: "LOCAL",
          model: null,
          limitations: [
            "OpenAI returned 429 (credit_balance_exhausted / insufficient_quota).",
          ],
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    render(<DashboardChat />);
    const user = userEvent.setup();
    await user.click(
      screen.getByRole("button", { name: /how is the score calculated\?/i }),
    );

    await waitFor(() => {
      expect(screen.getByText(/^Local report data$/)).toBeInTheDocument();
      expect(screen.getByText(/starts at 50/i)).toBeInTheDocument();
      expect(screen.getByText(/insufficient_quota/i)).toBeInTheDocument();
    });
  });
});
