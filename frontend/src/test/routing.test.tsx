import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../contexts/AuthContext";
import { ThemeProvider } from "../contexts/ThemeContext";
import { AppRoutes } from "../App";

function renderApp(initialEntries: string[]) {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={initialEntries}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}

describe("routing and landing page", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders the required landing heading", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: "UNAUTHORIZED", message: "Auth required", details: {} },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } },
      ),
    );

    renderApp(["/"]);
    expect(
      await screen.findByRole("heading", {
        name: /verify what you see\. trust what you share\./i,
      }),
    ).toBeInTheDocument();
  });

  it("redirects unauthenticated users from protected routes to login", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: "UNAUTHORIZED", message: "Auth required", details: {} },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } },
      ),
    );

    renderApp(["/dashboard"]);
    expect(
      await screen.findByRole("heading", { name: /sign in/i }),
    ).toBeInTheDocument();
  });
});
