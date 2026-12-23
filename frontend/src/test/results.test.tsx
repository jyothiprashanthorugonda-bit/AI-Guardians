import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../contexts/AuthContext";
import { ThemeProvider } from "../contexts/ThemeContext";
import { AppRoutes } from "../App";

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

const mockUser = {
  id: "u1",
  name: "Ada",
  email: "ada@example.com",
  created_at: "2026-12-22T00:00:00Z",
};

const baseReport = {
  id: "rep-1",
  image_id: "img-1",
  caption: '<img src=x onerror="alert(1)"> test caption',
  source_url: "javascript:alert(1)",
  created_at: "2026-12-22T10:00:00Z",
  completed_at: "2026-12-22T10:00:05Z",
  status: "COMPLETED",
  stage: "verdict",
  verdict: "INSUFFICIENT_EVIDENCE",
  confidence: null,
  discrepancies: [],
  vision: {
    objects: [],
    landmarks: [],
    ocr_text: "",
    scene: "",
    earlier_appearances: [],
  },
  evidence_strength: "NONE",
  mode: "DEVELOPMENT",
  summary: "Insufficient evidence.",
  explanation: "Not enough reliable sources.",
  findings: {
    visual: { status: "UNKNOWN", detail: "Not checked." },
    metadata: { status: "UNKNOWN", detail: "No metadata available." },
    temporal: { status: "UNKNOWN", detail: "Unknown." },
    geographical: { status: "UNKNOWN", detail: "Unknown." },
    contextual: { status: "UNKNOWN", detail: "Unknown." },
  },
  metadata: { available: false, fields: {} },
  claims: [],
  supporting_evidence: [],
  contradicting_evidence: [],
  other_evidence: [],
  limitations: ["Earlier appearances of this image were not checked."],
  error: null,
};

describe("Results page", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders DEVELOPMENT banner, hides null confidence, blocks unsafe URLs, and renders captions as plain text", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(JSON.stringify(mockUser), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify(baseReport), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );

    renderRoute("/reports/rep-1");

    expect(
      await screen.findByText(/development mode: no real verification performed/i),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/no metadata available\. this alone says nothing about authenticity\./i),
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/preliminary score \(uncalibrated\)/i),
    ).not.toBeInTheDocument();
    expect(
      screen.getByText('<img src=x onerror="alert(1)"> test caption'),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: /javascript:alert/i }),
    ).not.toBeInTheDocument();
  });

  it("shows FAILED state with retry button and no verdict", async () => {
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
            ...baseReport,
            status: "FAILED",
            verdict: null,
            error: { code: "PIPELINE_ERROR", message: "Upstream service failed." },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );

    renderRoute("/reports/rep-1");
    await waitFor(() => {
      expect(screen.getByText(/analysis failed/i)).toBeInTheDocument();
      expect(
        screen.getByRole("link", { name: /retry verification/i }),
      ).toBeInTheDocument();
      expect(
        screen.queryByText(/insufficient evidence/i),
      ).not.toBeInTheDocument();
    });
  });
});
