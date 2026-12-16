import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Settings } from "../pages/Settings";
import { demoUser, jsonResponse, mockApi, renderApp } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("Settings page", () => {
  it("never shows a saved key and keeps autofill away from the fields", async () => {
    mockApi({ "GET /api/auth/me/": () => jsonResponse({ user: demoUser }) });
    renderApp(<Settings />, { path: "/settings", route: "/settings" });
    const key = await screen.findByLabelText("API key");
    expect(key).toHaveValue("");
    expect(key).toHaveAttribute("type", "password");
    expect(key).toHaveAttribute("autocomplete", "new-password");
    expect(screen.getByLabelText("Model name (optional)")).toHaveAttribute("autocomplete", "off");
  });

  it("sends only the fields that changed meaning: no key when the box is empty", async () => {
    const { calls } = mockApi({
      "GET /api/auth/me/": () => jsonResponse({ user: demoUser }),
      "PATCH /api/auth/settings/": () => jsonResponse({ user: demoUser }),
    });
    renderApp(<Settings />, { path: "/settings", route: "/settings" });
    await userEvent.click(await screen.findByRole("button", { name: "Save settings" }));
    expect(await screen.findByText("Settings saved.")).toBeInTheDocument();
    expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ provider: "gemini", model_name: "" });
  });

  it("reports the result of the connection test", async () => {
    mockApi({
      "GET /api/auth/me/": () => jsonResponse({ user: demoUser }),
      "POST /api/auth/settings/test-key/": () => jsonResponse({ detail: "The AI provider rejected your API key.", fields: {} }, 502),
    });
    renderApp(<Settings />, { path: "/settings", route: "/settings" });
    await userEvent.click(await screen.findByRole("button", { name: "Test connection" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("rejected your API key");
  });
});
