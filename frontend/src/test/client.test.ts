import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "../api/client";
import { jsonResponse, mockApi } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("sends the CSRF token on writes but not on reads", async () => {
    document.cookie = "csrftoken=abc123";
    const { calls } = mockApi({
      "GET /api/ping/": () => jsonResponse({ ok: true }),
      "POST /api/ping/": () => jsonResponse({ ok: true }),
    });
    await api.get("/api/ping/");
    await api.post("/api/ping/", { a: 1 });
    expect(calls[0].headers["X-CSRFToken"]).toBeUndefined();
    expect(calls[1].headers["X-CSRFToken"]).toBe("abc123");
    expect(calls[1].headers["Content-Type"]).toBe("application/json");
  });

  it("turns error bodies into ApiError with field messages", async () => {
    mockApi({
      "POST /api/x/": () => jsonResponse({ detail: "Please check the highlighted fields.", fields: { name: ["Required."] } }, 400),
    });
    const error = await api.post("/api/x/", {}).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toBe("Please check the highlighted fields.");
    expect((error as ApiError).fields.name).toEqual(["Required."]);
  });

  it("uses friendly messages when the body is not JSON", async () => {
    mockApi({ "GET /api/x/": () => new Response("<html>Bad gateway</html>", { status: 502 }) });
    const error = (await api.get("/api/x/").catch((e: unknown) => e)) as ApiError;
    expect(error.message).toMatch(/server had a problem/i);
  });

  it("reports a network failure clearly", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const error = (await api.get("/api/x/").catch((e: unknown) => e)) as ApiError;
    expect(error.status).toBe(0);
    expect(error.message).toMatch(/can't reach the server/i);
  });

  it("refreshes the CSRF cookie and retries once when the token is rejected", async () => {
    let attempts = 0;
    const { calls } = mockApi({
      "POST /api/x/": () => {
        attempts += 1;
        return attempts === 1
          ? jsonResponse({ detail: "CSRF check failed. Reload the page and try again.", fields: {} }, 403)
          : jsonResponse({ ok: true });
      },
      "GET /api/auth/me/": () => jsonResponse({ user: null }),
    });
    await expect(api.post("/api/x/", {})).resolves.toEqual({ ok: true });
    expect(calls.map((c) => `${c.method} ${c.url}`)).toEqual(["POST /api/x/", "GET /api/auth/me/", "POST /api/x/"]);
  });

  it("does not retry forever on a persistent CSRF failure", async () => {
    mockApi({
      "POST /api/x/": () => jsonResponse({ detail: "CSRF check failed.", fields: {} }, 403),
      "GET /api/auth/me/": () => jsonResponse({ user: null }),
    });
    await expect(api.post("/api/x/", {})).rejects.toBeInstanceOf(ApiError);
  });
});
