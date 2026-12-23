import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../contexts/AuthContext";
import { ThemeProvider } from "../contexts/ThemeContext";
import { AppRoutes } from "../App";

const mockUser = {
  id: "u1",
  name: "Ada",
  email: "ada@example.com",
  created_at: "2026-12-22T00:00:00Z",
};

function renderRoute(path: string) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}

describe("History and Dashboard pages", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Dashboard empty state from live stats endpoint", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify(mockUser), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            status: "ok",
            database: "ok",
            providers: {
              llm: "not_configured",
              search: "not_configured",
              reverse_image: "not_configured",
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            total: 0,
            by_verdict: {
              TRUE: 0,
              MISLEADING: 0,
              FALSE: 0,
              INSUFFICIENT_EVIDENCE: 0,
            },
            failed: 0,
            recent: [],
            daily_counts: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );

    renderRoute("/dashboard");
    expect(
      await screen.findByText(/no verification reports yet/i),
    ).toBeInTheDocument();
  });

  it("opens confirmation dialog before deleting a report in History", async () => {
    const sampleReport = {
      id: "rep-del",
      image_id: "img-1",
      caption: "Sample report for delete test",
      source_url: null,
      created_at: "2026-12-22T10:00:00Z",
      completed_at: "2026-12-22T10:00:05Z",
      status: "COMPLETED",
      stage: "verdict",
      verdict: "FALSE",
      confidence: 60,
      discrepancies: [],
      vision: {
        objects: [],
        landmarks: [],
        ocr_text: "",
        scene: "",
        earlier_appearances: [],
      },
      evidence_strength: "MODERATE",
      mode: "LIVE",
      summary: "False claim",
      explanation: "Refuted.",
      findings: {
        visual: { status: "UNKNOWN", detail: "" },
        metadata: { status: "UNKNOWN", detail: "" },
        temporal: { status: "UNKNOWN", detail: "" },
        geographical: { status: "UNKNOWN", detail: "" },
        contextual: { status: "UNKNOWN", detail: "" },
      },
      metadata: { available: false, fields: {} },
      claims: [],
      supporting_evidence: [],
      contradicting_evidence: [],
      other_evidence: [],
      limitations: [],
      error: null,
    };

    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify(mockUser), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            items: [sampleReport],
            total: 1,
            page: 1,
            page_size: 10,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );

    renderRoute("/history");
    expect(
      await screen.findByText(/sample report for delete test/i),
    ).toBeInTheDocument();

    const user = userEvent.setup();
    await user.click(
      screen.getByRole("button", {
        name: /delete report sample report for delete test/i,
      }),
    );

    await waitFor(() => {
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      expect(
        screen.getByText(/delete verification report\?/i),
      ).toBeInTheDocument();
    });
  });
});
