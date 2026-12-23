import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../contexts/AuthContext";
import { ThemeProvider } from "../contexts/ThemeContext";
import { AppRoutes } from "../App";

function renderVerify() {
  return render(
    <ThemeProvider>
      <MemoryRouter initialEntries={["/verify"]}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    </ThemeProvider>,
  );
}

describe("Verify page", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("rejects unsupported file types client-side", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          id: "u1",
          name: "Ada",
          email: "ada@example.com",
          created_at: "2026-12-22T00:00:00Z",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    renderVerify();
    await screen.findByText(/third-party ai processing notice/i);

    const input = document.getElementById(
      "verify-image-input",
    ) as HTMLInputElement;
    const badFile = new File(["gifdata"], "anim.gif", { type: "image/gif" });
    const user = userEvent.setup({ applyAccept: false });
    await user.upload(input, badFile);

    expect(
      await screen.findByText(
        /only jpeg, png, and webp images are supported/i,
      ),
    ).toBeInTheDocument();
  });

  it("uploads an image and renders neutral missing-EXIF message and limitations", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            id: "u1",
            name: "Ada",
            email: "ada@example.com",
            created_at: "2026-12-22T00:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            image_id: "img-123",
            width: 800,
            height: 600,
            format: "PNG",
            size_bytes: 1024,
          }),
          { status: 201, headers: { "Content-Type": "application/json" } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            image_id: "img-123",
            width: 800,
            height: 600,
            format: "PNG",
            size_bytes: 1024,
            metadata: {
              available: false,
              status: "UNKNOWN",
              fields: {},
              geolocation: null,
              software_hint: null,
              note: "No metadata available. This alone says nothing about authenticity.",
            },
            vision: {
              available: false,
              mode: "DEVELOPMENT",
              provider: null,
              objects: [],
              landmarks: [],
              ocr_text: "",
              scene: "",
              manipulation_hints: [],
              earlier_appearances: [],
              observation_note: "Vision analysis has not been run yet.",
            },
            limitations: ["Earlier appearances of this image were not checked."],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );

    renderVerify();
    await screen.findByText(/third-party ai processing notice/i);

    const user = userEvent.setup();
    const input = document.getElementById(
      "verify-image-input",
    ) as HTMLInputElement;
    const validFile = new File(["pngbytes"], "photo.png", { type: "image/png" });
    await user.upload(input, validFile);

    await user.type(
      screen.getByLabelText(/caption or claim/i),
      "Bridge scene photographed in London yesterday.",
    );
    await user.click(
      screen.getByRole("button", { name: /upload & inspect metadata/i }),
    );

    await waitFor(() => {
      expect(
        screen.getByText(
          /no metadata available\. this alone says nothing about authenticity\./i,
        ),
      ).toBeInTheDocument();
      expect(
        screen.getByText(/earlier appearances of this image were not checked\./i),
      ).toBeInTheDocument();
      expect(
        screen.getByText(/development mode: no real verification performed/i),
      ).toBeInTheDocument();
    });
  });
});
