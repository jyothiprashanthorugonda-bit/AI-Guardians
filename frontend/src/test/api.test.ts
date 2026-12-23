import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiClientError, setUnauthorizedHandler } from "../lib/api";

describe("typed API client", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    setUnauthorizedHandler(null);
  });

  it("includes credentials and parses JSON responses", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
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
    );

    const data = await api.health();
    expect(data.database).toBe("ok");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/health",
      expect.objectContaining({ credentials: "include" }),
    );
  });

  it("triggers unauthorized handler on 401 and throws ApiClientError", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);

    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: "UNAUTHORIZED",
            message: "Authentication required.",
            details: {},
          },
        }),
        { status: 401, headers: { "Content-Type": "application/json" } },
      ),
    );

    await expect(api.updateProfile({ name: "Ada" })).rejects.toMatchObject({
      name: "ApiClientError",
      status: 401,
      code: "UNAUTHORIZED",
    } satisfies Partial<ApiClientError>);
    expect(handler).toHaveBeenCalledTimes(1);
  });
});
